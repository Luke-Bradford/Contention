"""A three-storey plastered brick house with a tiled pitched roof, war-worn (#491, #462 slot `corner_house`).

Run headless in Blender 5.x:
    blender -b -P tools/art/pipeline/corner_house_kit.py -- --out D:/Contention/work/462-assets --place=21,24,90
        [--bays 10] [--storeys 3] [--seed 5] [--plaster-loss 0.3] [--roof-loss 0.25] [--wear 0.6]
        [--no-bake] [--preview DIR]

Geometry, not paint: brick walls with window openings; a plaster skin that has fallen away in patches (the
brick shows 2 cm behind it); timber windows in the panel block's states; a pitched roof of tiles on battens and
rafters with holes through it; brick gables and chimneys; eaves gutter and downpipes; a porch.
Long side on X, front (porch) faces -Y, pivot at the base centre. Fictional and generic (ADR-0008).
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import blockplan  # noqa: E402
import kitrun  # noqa: E402
import panel_block_kit as pb  # noqa: E402
from assetlib import Layer, MeshBuilder  # noqa: E402

BAY = 2.6
STOREY = 3.0
PLINTH = 0.5
DEPTH = 13.0
WALL_T = 0.42      # brick wall thickness behind the plaster
SKIN = 0.02        # plaster thickness
CELL = 0.2         # plaster and tile patch size
PITCH = math.radians(36.0)
OVERHANG = 0.45

LAYERS = pb.LAYERS + [
    Layer("brick", "Bricks105", (0.50, 0.36, 0.31), 1.6, dirt=0.80, wear=0.30, wear_rgb=(0.50, 0.44, 0.38)),
    Layer("house_plaster", "Plaster007", (0.70, 0.64, 0.50), 1.8, dirt=0.85, wear=0.45, wear_rgb=(0.52, 0.48, 0.42)),
    Layer("roof_tile", "RoofingTiles012A", (0.50, 0.33, 0.29), 1.4, dirt=0.85, wear=0.20),
    Layer("timber", "Wood099", (0.30, 0.24, 0.19), 0.9, dirt=0.60, wear=0.20),
]


def build(bays: int, storeys: int, seed: int, plaster_loss: float, roof_loss: float, wear: float):
    rng = random.Random(seed)
    b = MeshBuilder()
    length = bays * BAY
    eaves = PLINTH + storeys * STOREY
    rise = (DEPTH / 2) * math.tan(PITCH)
    plaster_gone = blockplan.patches(rng, plaster_loss)
    faces = [   # (facade, its length, is the front)
        (pb.Facade(b, (0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), length, True),
        (pb.Facade(b, (length, DEPTH), (-1.0, 0.0), (0.0, -1.0)), length, False),
        (pb.Facade(b, (0.0, DEPTH), (0.0, -1.0), (1.0, 0.0)), DEPTH, False),
        (pb.Facade(b, (length, 0.0), (0.0, 1.0), (-1.0, 0.0)), DEPTH, False),
    ]
    door_bay = bays // 2
    for n, (f, span, is_front) in enumerate(faces):
        f.box(0.0, span, -0.04, WALL_T, 0.0, PLINTH, "plinth")
        cols = round(span / BAY)
        openings = []
        for i in range(cols):
            u0, uc = i * span / cols, (i + 0.5) * span / cols
            for s in range(storeys):
                z0 = PLINTH + s * STOREY
                if is_front and i == door_bay and s == 0:
                    o = (uc - 0.65, uc + 0.65, z0 + 0.02, z0 + 2.25)
                else:
                    o = (uc - 0.55, uc + 0.55, z0 + 0.95, z0 + 2.55)
                openings.append(o)
                f.panel(u0, u0 + span / cols, z0, z0 + STOREY, o, "brick", d0=SKIN, d1=WALL_T)
                if is_front and i == door_bay and s == 0:
                    f.box(o[0], o[1], 0.20, 0.26, o[2], o[3], "metal_door")
                    f.box(o[0] - 0.1, o[1] + 0.1, 0.7, 0.73, o[2], o[3] + 0.1, "interior")
                    continue
                state = rng.choice(("open", "open", "broken", "boarded", "burnt")) if rng.random() < wear else "whole"
                pb.window(f, o, rng, d=SKIN + 0.05, frame="frame_wood", state=state)

        def keep(i, j, span=span, openings=openings, n=n):   # plaster: not over openings, not where it fell
            u, z = (i + 0.5) * CELL, PLINTH + (j + 0.5) * CELL
            if any(o[0] < u < o[1] and o[2] < z < o[3] for o in openings):
                return False
            low = max(0.0, 1.0 - (z - PLINTH) / 2.5) * 0.25          # more falls near the ground and corners
            edge = max(0.0, 1.0 - min(u, span - u) / 1.5) * 0.2
            return not plaster_gone(u + 100.0 * n, z, low + edge)
        f.b.sheet(round(span / CELL), round(storeys * STOREY / CELL), CELL, CELL, keep,
                  lambda u, w, d, f=f: f.at(u, PLINTH + w, d), SKIN, "house_plaster")
        f.box(-0.06, span + 0.06, -0.10, 0.0, eaves - 0.25, eaves, "house_plaster")   # cornice under the eaves

    b.box((WALL_T, WALL_T, PLINTH), (length - WALL_T, DEPTH - WALL_T, eaves - 0.3), "interior")   # dark core
    b.box((0.0, 0.0, eaves - 0.3), (length, DEPTH, eaves), "timber")                               # attic floor

    # porch over the door, steps up to it
    uc = (door_bay + 0.5) * BAY
    b.box((uc - 1.2, -1.5, PLINTH + 2.45), (uc + 1.2, 0.0, PLINTH + 2.55), "timber")
    b.box_rot((uc, -0.85, PLINTH + 2.80), (2.7, 1.9, 0.06), (math.radians(14), 0.0, 0.0), "roof_tile")
    for x in (uc - 1.1, uc + 1.1):
        b.box((x - 0.06, -1.45, 0.0), (x + 0.06, -1.33, PLINTH + 2.45), "timber")
    for k in range(3):
        b.box((uc - 1.0, -0.3 * (k + 1), 0.0), (uc + 1.0, -0.3 * k, PLINTH * (3 - k) / 3), "concrete_raw")

    # brick gables up to the ridge, and the two roof slopes
    for x, off in ((0.0, WALL_T), (length - WALL_T, WALL_T)):
        b.extrude([(x, 0.0, eaves), (x, DEPTH, eaves), (x, DEPTH / 2, eaves + rise)], (off, 0.0, 0.0), "brick")
    slope_len = (DEPTH / 2 + OVERHANG) / math.cos(PITCH)
    tiles_gone = blockplan.patches(rng, roof_loss)
    for side in (1, -1):   # 1 = front slope (faces -Y), -1 = rear slope
        y_eave = -OVERHANG if side == 1 else DEPTH + OVERHANG
        z_eave = eaves - OVERHANG * math.tan(PITCH)

        def at(u, v, d, side=side, y_eave=y_eave, z_eave=z_eave):
            # v runs up the slope from the eave; d goes into the roof (down, away from the outer face)
            return (u - OVERHANG, y_eave + side * (v * math.cos(PITCH) + d * math.sin(PITCH)),
                    z_eave + v * math.sin(PITCH) - d * math.cos(PITCH))
        nu, nv = round((length + 2 * OVERHANG) / CELL), round(slope_len / CELL)
        b.sheet(nu, nv, CELL, slope_len / nv,
                lambda i, j, side=side: not tiles_gone(i * CELL + 300.0 * side, j * CELL, 0.12 if j > nv - 3 else 0.0),
                at, 0.05, "roof_tile")
        for k in range(int((length + 2 * OVERHANG) / 0.9) + 1):   # rafters
            p0, p1 = at(k * 0.9 + 0.1, 0.1, 0.13), at(k * 0.9 + 0.1, slope_len - 0.05, 0.13)
            mid = tuple((a + c) / 2 for a, c in zip(p0, p1))
            b.box_rot(mid, (0.07, slope_len - 0.15, 0.14), (side * PITCH, 0.0, 0.0), "timber")
        for k in range(2, nv, 3):                                  # battens the tiles hung on
            p = at((length + 2 * OVERHANG) / 2, k * slope_len / nv, 0.065)
            b.box_rot(p, (length + 2 * OVERHANG - 0.1, 0.05, 0.03), (side * PITCH, 0.0, 0.0), "timber")
        gy = y_eave - side * 0.07                                  # gutter and downpipes
        b.tube((-OVERHANG, gy, z_eave - 0.02), (length + OVERHANG, gy, z_eave - 0.02), 0.07, "metal_dark")
        for x in (0.2, length - 0.2):
            wall_y = -0.08 if side == 1 else DEPTH + 0.08
            b.tube((x, gy, z_eave - 0.05), (x, wall_y, z_eave - 0.6), 0.045, "metal_dark")
            b.tube((x, wall_y, z_eave - 0.6), (x, wall_y, 0.2), 0.045, "metal_dark")
    b.box((-OVERHANG, DEPTH / 2 - 0.15, eaves + rise - 0.02), (length + OVERHANG, DEPTH / 2 + 0.15, eaves + rise + 0.06), "roof_tile")

    for fx in (0.28, 0.72):   # chimneys through the rear slope
        cx, cy = length * fx, DEPTH * 0.62
        b.box((cx - 0.35, cy - 0.3, eaves - 0.2), (cx + 0.35, cy + 0.3, eaves + rise + 0.9), "brick")
        b.box((cx - 0.42, cy - 0.37, eaves + rise + 0.9), (cx + 0.42, cy + 0.37, eaves + rise + 1.0), "concrete_raw")

    pb.rubble(b, length * 0.82, -0.6, 3.2, 0.7, rng)   # fallen plaster, tiles and brick by the worst corner

    for v in b.bm.verts:   # pivot at the base centre
        v.co.x -= length / 2
        v.co.y -= DEPTH / 2
    return b, (length, DEPTH, eaves + rise)


def main():
    ap = argparse.ArgumentParser()
    kitrun.add_common_args(ap, "corner_house")
    ap.add_argument("--bays", type=int, default=10)
    ap.add_argument("--storeys", type=int, default=3)
    ap.add_argument("--plaster-loss", type=float, default=0.30, help="share of the plaster that has fallen, 0..0.9")
    ap.add_argument("--roof-loss", type=float, default=0.25, help="share of the roof tiles gone, 0..0.9")
    ap.add_argument("--wear", type=float, default=0.6, help="share of windows broken, open, boarded or burnt")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not (3 <= a.bays <= 30 and 1 <= a.storeys <= 6 and 0.0 <= a.plaster_loss <= 0.9
            and 0.0 <= a.roof_loss <= 0.9 and 0.0 <= a.wear <= 1.0):
        raise SystemExit("--bays 3..30, --storeys 1..6, --plaster-loss 0..0.9, --roof-loss 0..0.9, --wear 0..1")
    h = PLINTH + a.storeys * STOREY
    kitrun.produce(a, lambda: build(a.bays, a.storeys, a.seed, a.plaster_loss, a.roof_loss, a.wear), LAYERS,
                   pb.GROUND,
                   [("rts", (38.0, -72.0, 62.0), (0.0, 0.0, h * 0.5), 60.0),
                    ("close", (7.0, -13.0, 4.0), (-1.0, 0.0, 5.5), 24.0)],
                   {"front": "-Y (porch)", "entrances_face": "-Y"})


if __name__ == "__main__":
    main()
