"""Street props for the look-dev street (#541, part of #462): what stands between the buildings.

Run headless in Blender 5.x (CPU; under a minute each at 2K masks):
    blender -b -P tools/art/pipeline/street_props_kit.py -- --kind barrier --id barrier_a --out D:/Contention/work/541/staging
        [--seed 3] [--damage 0.5] [--tipped] [--count 11] [--end-post] [--place "0.6,33,2;3.7,33.2,-3"]
        [--no-bake] [--preview DIR]

  --kind barrier       a precast concrete road barrier, 3 m, chipped; --tipped lays it on its side. It stands on the
                       road, so its base is at propplan.ROAD_TOP_M (the street's carriageway is sunk).
  --kind yard_wall     a run of --count precast panels (2 m) between posts; --damage is the share of panels that
                       lean, are cracked, holed, fallen or missing. --end-post adds the post that closes the run.
  --kind mesh_fence    --count bays (2.5 m) of wire mesh on steel posts; --damage is how slack and torn it is.
  --kind picket_fence  --count bays (2 m) of timber pickets on two rails; --damage is the share of boards lost.

Geometry, not paint: chips are missing concrete, a hole is a hole with its reinforcement in it, every wire of the
mesh and every board is modelled. Long side on X, the street side is -Y, pivot on the fence line at the middle of
the run. Which panel fell and where a chip is are decided in propplan.py (tested). Fictional and generic: no
maker's profile, no markings (ADR-0008). Nothing is written into the repo.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import kitrun  # noqa: E402
import propplan  # noqa: E402
from assetlib import Layer, MeshBuilder  # noqa: E402
from mathutils import Matrix  # noqa: E402

KINDS = ("barrier", "yard_wall", "mesh_fence", "picket_fence")
COUNT = {"barrier": (1, 1, 1), "yard_wall": (11, 3, 30), "mesh_fence": (8, 1, 20), "picket_fence": (6, 1, 20)}  # default, min, max

BARRIER_LENGTH = 3.0
# yard wall
PANEL_PITCH = 2.0      # post centre to post centre
POST = 0.22            # post side
POST_H = 2.2
PANEL_Z0 = 0.03        # gap under a panel
PANEL_H = 2.0
PANEL_T = 0.07
RIM = 0.015            # how far the frame stands proud of a panel's face
NU, NV = 18, 20        # cells across and up a panel (about 0.1 m)
BREAK_JITTER = 0.045   # how far a corner on a broken edge is moved off the cell grid
# wire-mesh fence
BAY = 2.5
MESH_H = 1.6
MESH_Z0 = 0.08
MESH_PITCH = 0.08      # real chain link is 0.05 to 0.06: a little coarser, so a wire is not lost between pixels
WIRE_R = 0.003
# picket fence
PICKET_BAY = 2.0
PICKET_PITCH = 0.115
PICKET = (0.085, 0.02, 1.15)   # board width, thickness, height
RAILS_Z = (0.35, 0.95)         # the two rails the boards are nailed to

CONCRETE_WEAR = (0.50, 0.48, 0.44)
NO_BEVEL = ("fence_wire", "rebar")
LAYERS = [
    Layer("barrier_concrete", "Concrete046", (0.50, 0.50, 0.49), 1.6, dirt=0.80, wear=0.55, wear_rgb=CONCRETE_WEAR),
    Layer("barrier_concrete_b", "Concrete034", (0.52, 0.52, 0.52), 2.0, dirt=0.80, wear=0.55, wear_rgb=CONCRETE_WEAR),
    Layer("wall_panel", "Concrete046", (0.50, 0.50, 0.50), 2.2, dirt=0.90, wear=0.45, wear_rgb=CONCRETE_WEAR),
    Layer("wall_panel_b", "Concrete034", (0.48, 0.48, 0.48), 2.5, dirt=0.90, wear=0.45, wear_rgb=CONCRETE_WEAR),
    Layer("wall_panel_c", "Concrete046", (0.42, 0.42, 0.43), 1.7, dirt=0.90, wear=0.45, wear_rgb=CONCRETE_WEAR),
    Layer("wall_post", "Concrete034", (0.46, 0.46, 0.46), 1.8, dirt=0.90, wear=0.50, wear_rgb=CONCRETE_WEAR),
    Layer("broken_concrete", "Concrete049", (0.62, 0.60, 0.56), 0.9, dirt=0.60, wear=0.10),
    Layer("rebar", tint=(0.15, 0.07, 0.04), roughness=0.75, metallic=0.3, dirt=0.30, wear=0.0),
    Layer("fence_post", "Metal064", (0.42, 0.36, 0.33), 0.8, metallic=0.4, dirt=0.60, wear=0.30, wear_rgb=(0.30, 0.17, 0.10)),
    Layer("fence_wire", tint=(0.17, 0.11, 0.08), roughness=0.70, metallic=0.5, dirt=0.20, wear=0.0),
    Layer("picket_paint", "Wood099", (0.26, 0.38, 0.40), 0.7, dirt=0.75, wear=0.85, wear_rgb=(0.36, 0.33, 0.29)),
    Layer("picket_bare", "Wood099", (0.30, 0.36, 0.43), 0.7, dirt=0.80, wear=0.30, wear_rgb=(0.36, 0.33, 0.29)),
]
ROAD = Layer("ground_preview", "Asphalt031", (0.55, 0.55, 0.55), 4.0)
YARD = Layer("ground_preview", "Grass004", (0.45, 0.42, 0.33), 3.0)


def rot_x(angle):
    return Matrix.Rotation(angle, 4, "X")


def build_barrier(rng, damage: float, tipped: bool):
    b = MeshBuilder()
    half = BARRIER_LENGTH / 2
    rings, chips = propplan.barrier_rings(BARRIER_LENGTH, rng, damage)
    b.loft([[(x - half, y, z) for y, z in pts] for x, pts in rings],
           rng.choice(("barrier_concrete", "barrier_concrete_b")))
    top = propplan.BARRIER_PROFILE[4][1]
    for x in (-half * 0.56, half * 0.56):   # lifting loops cast into the top
        b.wire([(x - 0.07, 0.0, top - 0.04), (x - 0.07, 0.0, top + 0.05), (x - 0.03, 0.0, top + 0.09),
                (x + 0.03, 0.0, top + 0.09), (x + 0.07, 0.0, top + 0.05), (x + 0.07, 0.0, top - 0.04)], 0.008,
               "rebar", sides=6)
    for x, kind, depth in chips:   # the deepest chips reach the reinforcement
        if depth < 0.085:
            continue
        side = 1.0 if kind.endswith("right") else -1.0
        z = top - 0.10 if kind.startswith("top") else 0.05
        y = side * (0.03 if kind.startswith("top") else 0.18)
        x = min(half - 0.02, max(-half + 0.02, x - half))
        b.wire([(x - 0.12, y, z), (x, y + side * 0.01, z + 0.01), (x + rng.uniform(0.08, 0.16), y + side * rng.uniform(0.02, 0.06),
                                                                  z + rng.uniform(0.0, 0.05))], 0.006, "rebar", sides=6)
    if tipped:   # on its side: it rests on the edge of the toe and the edge of the top
        (y2, z2), (y4, z4) = propplan.BARRIER_PROFILE[2], propplan.BARRIER_PROFILE[4]
        b.move(0, rot_x(-(math.pi / 2 - math.atan2(y2 - y4, z4 - z2))))
    _, lo = propplan.bounds_size(b.points())
    b.move(0, Matrix.Translation((0.0, 0.0, propplan.ROAD_TOP_M - (lo[2] if tipped else 0.0))))
    return b


def panel(b: MeshBuilder, keep, layer: str, rng):
    """One wall panel in its own frame (u along 0..width, y through, w up from its bottom edge): the slab and a
    raised frame on both faces, each only where `keep` leaves concrete.
    Corners of the cell grid that lie on a break are moved up to BREAK_JITTER off the grid, so a broken edge is
    uneven (it still follows the cells); cast edges stay straight."""
    cu, cv = (PANEL_PITCH - POST) / NU, PANEL_H / NV
    kept = {(i, j) for i in range(NU) for j in range(NV) if keep(i, j)}
    shift = {}
    for i in range(1, NU):
        for j in range(1, NV):
            around = sum((a, c) in kept for a in (i - 1, i) for c in (j - 1, j))
            if 0 < around < 4:
                shift[(i, j)] = (rng.uniform(-BREAK_JITTER, BREAK_JITTER), rng.uniform(-BREAK_JITTER, BREAK_JITTER))

    def at(y0):
        def place(u, w, d):
            du, dw = shift.get((round(u / cu), round(w / cv)), (0.0, 0.0))
            return (u + du, y0 + d, w + dw)
        return place

    def rim(i, j):
        return (i, j) in kept and (i in (0, NU - 1) or j in (0, NV - 1))

    if len(kept) == NU * NV:   # a whole panel is a few boxes: the slab and the frame's four sides
        w, t = NU * cu, PANEL_T / 2
        b.box((0.0, -t, 0.0), (w, t, PANEL_H), layer)
        for y0, y1 in ((-t - RIM, -t), (t, t + RIM)):
            b.box((0.0, y0, 0.0), (w, y1, cv), layer)
            b.box((0.0, y0, PANEL_H - cv), (w, y1, PANEL_H), layer)
            b.box((0.0, y0, cv), (cu, y1, PANEL_H - cv), layer)
            b.box((w - cu, y0, cv), (w, y1, PANEL_H - cv), layer)
        return kept
    b.sheet(NU, NV, cu, cv, lambda i, j: (i, j) in kept, at(-PANEL_T / 2), PANEL_T, layer)
    for face in (-1, 1):
        if any(rim(i, j) for i in range(NU) for j in range(NV)):
            b.sheet(NU, NV, cu, cv, rim, at(-PANEL_T / 2 - RIM if face < 0 else PANEL_T / 2), RIM, layer)
    return kept


def debris(b: MeshBuilder, rng, x0, x1, count):
    """Broken concrete at the foot of a damaged panel."""
    for _ in range(count):
        e = rng.uniform(0.06, 0.28)
        size = (e, e * rng.uniform(0.6, 1.5), e * rng.uniform(0.3, 0.8))
        b.box_rot((rng.uniform(x0, x1), rng.uniform(-0.9, 0.9), size[2] * 0.4), size,
                  (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0.0, 3.1)), "broken_concrete")


def build_yard_wall(rng, damage: float, panels: int, end_post: bool):
    b = MeshBuilder()
    states = propplan.wall_states(panels, rng, damage)
    width = PANEL_PITCH - POST
    for k, state in enumerate(states):
        x0 = k * PANEL_PITCH + POST / 2
        layer = rng.choice(("wall_panel", "wall_panel", "wall_panel_b", "wall_panel_c"))
        stand = Matrix.Translation((x0, 0.0, PANEL_Z0))
        mark = b.mark()
        if state == "whole":
            panel(b, lambda i, j: True, layer, rng)
            b.move(mark, stand)
        elif state == "lean":
            panel(b, lambda i, j: True, layer, rng)
            b.move(mark, stand @ rot_x(math.radians(rng.choice((-1, 1)) * rng.uniform(3.0, 9.0))))
        elif state == "cracked":   # a top corner has broken off along a ragged diagonal
            left, reach = rng.random() < 0.5, rng.uniform(5.0, 11.0)
            wobble = [rng.uniform(-2.5, 2.5) for _ in range(NU)]
            panel(b, lambda i, j: (i if left else NU - 1 - i) + (NV - 1 - j) + wobble[i] > reach, layer, rng)
            b.move(mark, stand)
            debris(b, rng, x0, x0 + width, 14)
        elif state == "holed":
            kept = panel(b, propplan.hole_keep(NU, NV, rng), layer, rng)
            gone = [(i, j) for i in range(NU) for j in range(NV) if (i, j) not in kept]
            for i, j in rng.sample(gone, min(4, len(gone))):   # bent reinforcement left in the hole
                u, w = (i + 0.5) * width / NU, (j + 0.5) * PANEL_H / NV
                bend = rng.choice((-1, 1)) * rng.uniform(0.05, 0.25)
                b.wire([(u, 0.0, w - 0.35), (u + rng.uniform(-0.04, 0.04), bend * 0.4, w),
                        (u + rng.uniform(-0.1, 0.1), bend, w + rng.uniform(0.15, 0.4))], 0.006, "rebar", sides=6)
            b.move(mark, stand)
            debris(b, rng, x0, x0 + width, 20)
        elif state == "fallen":    # flat on the ground beside its bay, broken in two
            line = propplan.crack_line(NU, NV, rng)
            side = rng.choice((-1, 1))
            for part in (0, 1):
                mark = b.mark()
                panel(b, lambda i, j, part=part: (i < line[j]) == (part == 0), layer, rng)
                lie = (Matrix.Translation((x0 + part * rng.uniform(0.03, 0.15), side * rng.uniform(0.15, 0.4), PANEL_T / 2 + RIM))
                       @ Matrix.Rotation(math.radians(rng.uniform(-5.0, 5.0)), 4, "Z")
                       @ rot_x(-side * (math.pi / 2 - math.radians(rng.uniform(0.0, 4.0)))))
                b.move(mark, lie)
            debris(b, rng, x0, x0 + width, 16)
        else:                      # missing: carted away or in pieces
            debris(b, rng, x0, x0 + width, 26)
    for k in range(panels + (1 if end_post else 0)):
        mark = b.mark()
        b.box((-POST / 2, -POST / 2, 0.0), (POST / 2, POST / 2, POST_H), "wall_post")
        b.box((-POST / 2 - 0.02, -POST / 2 - 0.02, POST_H), (POST / 2 + 0.02, POST / 2 + 0.02, POST_H + 0.06), "wall_post")
        b.box((-POST / 2 - 0.08, -POST / 2 - 0.08, -0.05), (POST / 2 + 0.08, POST / 2 + 0.08, 0.06), "wall_post")
        near_gap = any(states[n] in propplan.GONE for n in (k - 1, k) if 0 <= n < panels)
        tilt = math.radians(rng.uniform(-4.0, 4.0)) if near_gap else math.radians(rng.uniform(-0.8, 0.8))
        b.move(mark, Matrix.Translation((k * PANEL_PITCH, 0.0, 0.0)) @ rot_x(tilt))
    b.move(0, Matrix.Translation((-panels * PANEL_PITCH / 2, 0.0, 0.0)))
    return b


def build_mesh_fence(rng, slack: float, bays: int):
    b = MeshBuilder()
    plan = propplan.fence_plan(bays, rng, slack)
    post_h = MESH_Z0 + MESH_H + 0.12

    def on_post(i, v):   # a point v metres up post i, which leans
        la, lb = plan["posts"][i]
        return (i * BAY + v * math.tan(la), v * math.tan(lb), v)

    for i in range(bays + 1):
        b.tube(on_post(i, -0.05), on_post(i, post_h), 0.03, "fence_post")
        b.box((i * BAY - 0.14, -0.14, -0.05), (i * BAY + 0.14, 0.14, 0.04), "wall_post")   # its concrete footing
    wires = propplan.diamond_wires(BAY, MESH_H, MESH_PITCH)
    for i, bay in enumerate(plan["bays"]):
        if bay["state"] == "gone":
            continue
        torn = bay["state"] == "torn"
        tear_at_right = rng.random() < 0.5

        def at(u, v, i=i, bay=bay, torn=torn, tear_at_right=tear_at_right):
            t = u / BAY
            left, right = on_post(i, MESH_Z0 + v), on_post(i + 1, MESH_Z0 + v)
            x, y, z = (left[a] + (right[a] - left[a]) * t for a in range(3))
            mid, up = 4.0 * t * (1.0 - t), v / MESH_H
            z -= bay["drop"] * mid * up
            y += bay["belly"] * mid * math.sin(math.pi * up)
            if torn:   # off one post: that end hangs down and folds out
                k = (t if tear_at_right else 1.0 - t) ** 1.6
                z = MESH_Z0 + (z - MESH_Z0) * (1.0 - 0.82 * k * up ** 0.5)
                y += 0.45 * k * up * (1.0 if bay["belly"] >= 0 else -1.0)
            return (x, y, max(0.01, z))
        for line in wires:
            b.wire([at(u, v) for u, v in line], WIRE_R, "fence_wire")
        n = 12
        for v in (0.0, MESH_H):   # the line wires the mesh is tied to
            b.wire([at(BAY * s / n, v) for s in range(n + 1)], WIRE_R * 1.4, "fence_wire")
    b.move(0, Matrix.Translation((-bays * BAY / 2, 0.0, 0.0)))
    return b


def build_picket_fence(rng, loss: float, bays: int):
    b = MeshBuilder()
    w, t, h = PICKET
    per_bay = round(PICKET_BAY / PICKET_PITCH)
    states = propplan.picket_states(per_bay * bays, rng, loss)
    for k in range(bays):
        mark = b.mark()
        for z in RAILS_Z:        # rails behind the boards
            b.box((0.0, t, z - 0.035), (PICKET_BAY, t + 0.045, z + 0.035), "picket_bare")
        for n in range(per_bay):
            state = states[k * per_bay + n]
            x = (n + 0.5) * PICKET_BAY / per_bay
            layer = "picket_paint" if rng.random() < 0.7 else "picket_bare"
            z0, top = 0.06 + rng.uniform(-0.02, 0.03), h + rng.uniform(-0.03, 0.03)
            if state == "missing":
                if rng.random() < 0.3:   # it lies where it fell
                    b.box_rot((x + rng.uniform(-0.4, 0.4), -rng.uniform(0.3, 1.0), t / 2), (h, w, t),
                              (0.0, 0.0, rng.uniform(0.0, math.pi)), layer)
                continue
            board = b.mark()
            if state == "broken":        # snapped off above the lower rail
                b.box((-w / 2, 0.0, z0), (w / 2, t, rng.uniform(0.42, 0.75)), layer)
            else:                        # a pointed board
                b.extrude([(-w / 2, 0.0, z0), (w / 2, 0.0, z0), (w / 2, 0.0, top - 0.05), (0.0, 0.0, top),
                           (-w / 2, 0.0, top - 0.05)], (0.0, t, 0.0), layer)
            swing = math.radians(rng.choice((-1, 1)) * rng.uniform(18.0, 70.0)) if state == "hanging" else math.radians(rng.uniform(-1.5, 1.5))
            # a hanging board has lost its top nail and swung about the lower one
            b.move(board, Matrix.Translation((x, 0.0, RAILS_Z[0])) @ Matrix.Rotation(swing, 4, "Y")
                   @ Matrix.Translation((0.0, 0.0, -RAILS_Z[0])))
        lean = math.radians(rng.uniform(-7.0, 7.0)) * min(1.0, loss * 2.5)
        b.move(mark, Matrix.Translation((k * PICKET_BAY, 0.0, 0.0)) @ rot_x(lean))
    for k in range(bays + 1):
        mark = b.mark()
        b.box((-0.045, t + 0.045, -0.05), (0.045, t + 0.135, 1.25), "picket_bare")
        b.move(mark, Matrix.Translation((k * PICKET_BAY, 0.0, 0.0)) @ rot_x(math.radians(rng.uniform(-3.0, 3.0)) * min(1.0, loss * 2.5)))
    b.move(0, Matrix.Translation((-bays * PICKET_BAY / 2, 0.0, 0.0)))
    return b


def build(kind: str, seed: int, damage: float, count: int, tipped: bool, end_post: bool):
    rng = random.Random(seed)
    if kind == "barrier":
        b = build_barrier(rng, damage, tipped)
    elif kind == "yard_wall":
        b = build_yard_wall(rng, damage, count, end_post)
    elif kind == "mesh_fence":
        b = build_mesh_fence(rng, damage, count)
    else:
        b = build_picket_fence(rng, damage, count)
    size, _ = propplan.bounds_size(b.points())   # the real extent: the importer checks the mesh against it
    return b, size


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    kitrun.add_common_args(ap, "barrier_a")
    ap.add_argument("--kind", choices=KINDS, required=True)
    ap.add_argument("--damage", type=float, default=0.5, help="0..0.9: chips, broken panels, slack mesh, lost boards")
    ap.add_argument("--count", type=int, default=0, help="panels or bays in the run (0 = the kind's default)")
    ap.add_argument("--tipped", action="store_true", help="barrier: lying on its side")
    ap.add_argument("--end-post", action="store_true", help="yard wall: add the post that closes the run")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    default, low, high = COUNT[a.kind]
    count = a.count or default
    if not (0.0 <= a.damage <= 0.9 and low <= count <= high):
        raise SystemExit(f"--damage 0..0.9; --count {low}..{high} for {a.kind}")
    if (a.tipped and a.kind != "barrier") or (a.end_post and a.kind != "yard_wall"):
        raise SystemExit("--tipped is for a barrier, --end-post for a yard wall")
    on_road = a.kind == "barrier"
    run = {"barrier": BARRIER_LENGTH, "yard_wall": count * PANEL_PITCH, "mesh_fence": count * BAY,
           "picket_fence": count * PICKET_BAY}[a.kind]
    back = max(6.0, run * 0.55)
    kitrun.produce(a, lambda: build(a.kind, a.seed, a.damage, count, a.tipped, a.end_post), LAYERS,
                   ROAD if a.kind in ("barrier", "yard_wall") else YARD,
                   [("rts", (55.0, -105.0, 95.0), (0.0, 0.0, 1.0), 60.0),
                    ("close", (back * 0.45, -back, 2.4), (0.0, 0.0, 0.8), 35.0)],
                   {"front": "-Y (street side)", "collision": "none", "kind": a.kind,
                    "base_z_m": propplan.ROAD_TOP_M if on_road else 0.0},
                   no_bevel=NO_BEVEL, ground_z=propplan.ROAD_TOP_M if on_road else 0.0)


if __name__ == "__main__":
    main()
