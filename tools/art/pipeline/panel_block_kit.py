"""Precast panel apartment block, modelled (not painted): the first asset through the hero pipeline (#479, #462).

Run headless in Blender 5.x (CPU, a few minutes):
    blender -b -P tools/art/pipeline/panel_block_kit.py -- --id panel_block_a --out D:/build/462-assets
        [--bays 14] [--storeys 9] [--seed 3] [--burnt 0.0] [--place -42,78,0] [--no-bake] [--preview DIR]

Every panel, joint, reveal, frame, sill, loggia, parapet, rail, door, canopy, drainpipe and roof fitting is
geometry. Surfaces are layers (assetlib.Layer): CC0 tiling sets projected in object space, dirtied and worn by
baked masks. Output follows the #462 hand-off (D:/build/462-assets/manifest.json): <id>/<id>.fbx, a LOD, baked
bc/n/orm/masks on one unique UV set, plus <id>/<id>.json with the layer list for a world-aligned master material.
Fictional and generic: no real building series is copied (ADR-0008). Nothing is written into the repo.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import pathlib
import random
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import assetlib  # noqa: E402
import blockplan  # noqa: E402
import handoff  # noqa: E402
from assetlib import Layer, MeshBuilder  # noqa: E402

BAY = 3.2          # panel width, m
STOREY = 2.8       # floor to floor, m
PLINTH = 0.9
DEPTH = 12.4
GABLE = 0.3        # gable wall thickness
PANEL_T = 0.25     # facade panel thickness
JOINT = 0.012      # half the open joint between panels
RECESS = 1.2       # loggia depth
PARAPET = 0.6

CONCRETE_WEAR = (0.46, 0.44, 0.40)
LAYERS = [
    Layer("concrete_panel", "Concrete034", (0.80, 0.77, 0.71), 2.5, dirt=0.80, wear=0.30),
    Layer("concrete_panel_b", "Concrete034", (0.60, 0.59, 0.56), 2.5, dirt=0.85, wear=0.30),   # panels were cast in
    Layer("concrete_panel_c", "Concrete034", (0.86, 0.81, 0.72), 2.5, dirt=0.75, wear=0.30),  # batches: none match
    Layer("concrete_raw", "Concrete042A", (0.70, 0.69, 0.66), 2.0, dirt=0.80, wear=0.35),
    Layer("plinth", "Concrete046", (0.50, 0.49, 0.47), 2.0, dirt=0.90, wear=0.40),
    Layer("plaster", "Plaster001", (0.80, 0.76, 0.68), 1.5, dirt=0.70, wear=0.25),
    Layer("parapet_a", "PaintedPlaster017", (0.33, 0.47, 0.60), 1.5, dirt=0.70, wear=0.65, wear_rgb=CONCRETE_WEAR),
    Layer("parapet_b", "PaintedPlaster017", (0.66, 0.54, 0.30), 1.5, dirt=0.70, wear=0.65, wear_rgb=CONCRETE_WEAR),
    Layer("parapet_c", "PaintedPlaster017", (0.40, 0.52, 0.43), 1.5, dirt=0.70, wear=0.65, wear_rgb=CONCRETE_WEAR),
    Layer("bitumen", "Asphalt031", (0.45, 0.45, 0.46), 3.0, dirt=0.60, wear=0.10),
    Layer("frame_wood", "Wood098", (0.42, 0.28, 0.18), 0.8, dirt=0.60, wear=0.45, wear_rgb=(0.50, 0.44, 0.36)),
    Layer("frame_white", tint=(0.78, 0.78, 0.75), roughness=0.45, dirt=0.55, wear=0.15),
    Layer("glass", tint=(0.020, 0.026, 0.030), roughness=0.07, dirt=0.45, wear=0.0),
    Layer("glass_curtain", tint=(0.17, 0.16, 0.14), roughness=0.12, dirt=0.45, wear=0.0),   # a net curtain behind
    Layer("sealant", tint=(0.030, 0.030, 0.030), roughness=0.90, dirt=0.30, wear=0.0),
    Layer("metal_sill", tint=(0.36, 0.37, 0.38), roughness=0.45, metallic=0.7, dirt=0.60, wear=0.20),
    Layer("metal_dark", tint=(0.070, 0.070, 0.075), roughness=0.55, metallic=0.5, dirt=0.50, wear=0.50,
          wear_rgb=(0.30, 0.16, 0.09)),
    Layer("metal_door", tint=(0.24, 0.11, 0.07), roughness=0.60, dirt=0.60, wear=0.55, wear_rgb=(0.28, 0.27, 0.26)),
    Layer("ac_white", tint=(0.74, 0.74, 0.72), roughness=0.40, dirt=0.70, wear=0.20),
    Layer("board", "Wood098", (0.52, 0.43, 0.31), 0.9, dirt=0.60, wear=0.20),
    Layer("room_a", "Plaster002", (0.47, 0.56, 0.46), 1.5, dirt=0.80, wear=0.50, wear_rgb=CONCRETE_WEAR),   # wallpaper
    Layer("room_b", "Plaster002", (0.68, 0.55, 0.38), 1.5, dirt=0.80, wear=0.50, wear_rgb=CONCRETE_WEAR),
    Layer("room_c", "Plaster002", (0.48, 0.55, 0.64), 1.5, dirt=0.80, wear=0.50, wear_rgb=CONCRETE_WEAR),
    Layer("rubble", "Concrete042A", (0.42, 0.40, 0.37), 1.2, dirt=0.90, wear=0.10),
    Layer("rebar", tint=(0.15, 0.07, 0.04), roughness=0.75, metallic=0.3, dirt=0.30, wear=0.0),
    Layer("cloth_a", tint=(0.62, 0.60, 0.56), roughness=0.95, dirt=0.30, wear=0.0),
    Layer("cloth_b", tint=(0.30, 0.36, 0.48), roughness=0.95, dirt=0.30, wear=0.0),
    Layer("interior", emit_dark=True),
]
GROUND = Layer("ground_preview", "Asphalt031", (0.55, 0.55, 0.55), 4.0)


class Facade:
    """Maps facade coordinates (u along, d inward from the outer face, z up) onto one side of the building."""

    def __init__(self, b: MeshBuilder, origin, along, inward):
        self.b, self.o, self.a, self.i = b, origin, along, inward

    def at(self, u, z, d):
        return (self.o[0] + u * self.a[0] + d * self.i[0], self.o[1] + u * self.a[1] + d * self.i[1], z)

    def box(self, u0, u1, d0, d1, z0, z1, layer):
        p, q = self.at(u0, z0, d0), self.at(u1, z1, d1)
        self.b.box(tuple(min(a, c) for a, c in zip(p, q)), tuple(max(a, c) for a, c in zip(p, q)), layer)

    def panel(self, u0, u1, z0, z1, opening, layer, d0=0.0, d1=PANEL_T):
        self.b.panel(u0, u1, z0, z1, d0, d1, opening, layer, at=self.at)

    def tube(self, p, q, r, layer):
        self.b.tube(self.at(*p), self.at(*q), r, layer)


WINDOW_STATES = ("whole", "open", "boarded", "broken", "burnt")


def window(f: Facade, o, rng, d=0.0, frame=None, state="whole", sill=True, backing=True):
    """Frame, mullion, glass, sill and what shows behind, in the opening o = (u0, u1, z0, z1) of a panel at depth d.

    state: whole; open (glass gone, frame left); boarded (planks over it); broken (one pane left);
    burnt (the fire took the glass and most of the joinery)."""
    if state not in WINDOW_STATES:
        raise ValueError(f"window state {state!r}")
    u0, u1, z0, z1 = o
    t = 0.06
    frame = frame or ("frame_wood" if rng.random() < 0.45 else "frame_white")
    if backing:
        f.box(u0 - 0.15, u1 + 0.15, d + 0.60, d + 0.63, z0 - 0.15, z1 + 0.15, "interior")
    if sill:
        f.box(u0 - 0.04, u1 + 0.04, d - 0.04, d + 0.13, z0 - 0.035, z0, "metal_sill")
    if state == "burnt":
        f.box(u0, u0 + t, d + 0.13, d + 0.20, z0, z0 + (z1 - z0) * rng.uniform(0.3, 0.8), frame)
        return
    for a, c in ((u0, u0 + t), (u1 - t, u1)):
        f.box(a, c, d + 0.13, d + 0.20, z0, z1, frame)
    for a, c in ((z0, z0 + t), (z1 - t, z1)):
        f.box(u0 + t, u1 - t, d + 0.13, d + 0.20, a, c, frame)
    w = u1 - u0
    m = u0 + w * (0.62 if rng.random() < 0.5 else 0.38) if w > 1.0 else None
    if m is not None:
        f.box(m - t / 2, m + t / 2, d + 0.135, d + 0.195, z0 + t, z1 - t, frame)
    if state == "boarded":   # planks nailed across from outside, never quite square
        n = 5
        h = (z1 - z0) / n
        for k in range(n):
            if rng.random() < 0.12:
                continue
            f.box(u0 - 0.05, u1 + 0.05, d + 0.07, d + 0.10, z0 + k * h + 0.01, z0 + (k + 1) * h - rng.uniform(0.01, 0.05), "board")
        return
    if state == "open":
        return
    if state == "broken":   # one pane survives
        if m is not None:
            f.box(u0 + t, m - t / 2, d + 0.160, d + 0.168, z0 + t, z1 - t, "glass")
        return
    split = u0 + t + (w - 2 * t) * rng.choice((0.0, 0.0, 0.3, 0.5, 1.0, 1.0))   # how far the curtain is drawn
    if split > u0 + t + 0.01:
        f.box(u0 + t, split, d + 0.160, d + 0.168, z0 + t, z1 - t, "glass_curtain")
    if split < u1 - t - 0.01:
        f.box(split, u1 - t, d + 0.160, d + 0.168, z0 + t, z1 - t, "glass")


def ac_unit(f: Facade, u, z):
    f.box(u, u + 0.80, -0.32, -0.02, z, z + 0.55, "ac_white")
    f.box(u + 0.08, u + 0.72, -0.335, -0.32, z + 0.07, z + 0.48, "metal_dark")
    f.box(u + 0.10, u + 0.16, -0.30, 0.0, z - 0.04, z, "metal_dark")
    f.box(u + 0.64, u + 0.70, -0.30, 0.0, z - 0.04, z, "metal_dark")


def loggia(f: Facade, u0, z0, rng, state="whole"):
    a0, a1 = u0 + 0.35, u0 + BAY - 0.35
    f.box(a0 - 0.10, a0, PANEL_T, RECESS, z0, z0 + STOREY, "plaster")
    f.box(a1, a1 + 0.10, PANEL_T, RECESS, z0, z0 + STOREY, "plaster")
    back = (a0 + 0.45, a1 - 0.45, z0 + 0.85, z0 + 2.30)
    f.panel(a0 - 0.10, a1 + 0.10, z0, z0 + STOREY, back, "plaster", d0=RECESS, d1=RECESS + 0.2)
    window(f, back, rng, d=RECESS, sill=False, state=state)
    f.box(a0, a1, PANEL_T, RECESS, z0, z0 + 0.12, "concrete_raw")                 # floor inside
    f.box(a0 - 0.05, a1 + 0.05, -0.14, 0.0, z0 - 0.06, z0 + 0.12, "concrete_raw")   # slab edge, proud of the wall
    paint = rng.choice(("parapet_a", "parapet_b", "parapet_c", "concrete_panel", "concrete_panel_b"))
    f.box(a0 + 0.02, a1 - 0.02, -0.11, -0.04, z0 + 0.15, z0 + 1.05, paint)
    f.tube((a0, z0 + 1.10, -0.075), (a1, z0 + 1.10, -0.075), 0.02, "metal_dark")
    for u in (a0 + 0.03, (a0 + a1) / 2, a1 - 0.03):
        f.tube((u, z0 + 0.12, -0.02), (u, z0 + 1.10, -0.075), 0.015, "metal_dark")
    glazed = rng.random() < 0.3
    if glazed:   # glazed in by the tenant, each one differently
        frame = rng.choice(("frame_wood", "frame_white"))
        n = rng.choice((3, 4))
        step = (a1 - a0) / n
        for k in range(n + 1):
            u = a0 + k * step
            f.box(max(a0, u - 0.03), min(a1, u + 0.03), -0.10, -0.05, z0 + 1.05, z0 + 2.55, frame)
        f.box(a0, a1, -0.10, -0.05, z0 + 2.50, z0 + 2.58, frame)
        f.box(a0, a1, -0.08, -0.072, z0 + 1.05, z0 + 2.50, "glass")
    if rng.random() < 0.35:   # a cupboard against the side wall
        side = a0 + 0.04 if rng.random() < 0.5 else a1 - 0.59
        f.box(side, side + 0.55, 0.50, 0.95, z0 + 0.12, z0 + rng.uniform(1.3, 1.9), rng.choice(("frame_wood", "ac_white")))
    if not glazed and rng.random() < 0.35:   # washing on a line
        f.tube((a0, z0 + 2.25, 0.12), (a1, z0 + 2.25, 0.12), 0.006, "metal_dark")
        u = a0 + rng.uniform(0.1, 0.4)
        while u < a1 - 0.6:
            wdt = rng.uniform(0.35, 0.6)
            f.box(u, u + wdt, 0.115, 0.125, z0 + 2.25 - rng.uniform(0.5, 0.9), z0 + 2.25, rng.choice(("cloth_a", "cloth_b")))
            u += wdt + rng.uniform(0.08, 0.5)


def entrance(f: Facade, uc, z0):
    f.box(uc - 0.70, uc + 0.70, 0.10, 0.16, z0 + 0.05, z0 + 2.15, "metal_door")
    f.box(uc - 0.02, uc + 0.02, 0.085, 0.10, z0 + 0.05, z0 + 2.15, "metal_dark")
    f.box(uc - 0.75, uc + 0.75, 0.60, 0.63, z0, z0 + 2.2, "interior")
    f.box(uc - 1.35, uc + 1.35, -1.50, 0.0, z0 + 2.32, z0 + 2.44, "concrete_raw")     # canopy
    for u in (uc - 1.25, uc + 1.25):
        f.tube((u, 0.0, -1.40), (u, z0 + 2.32, -1.40), 0.04, "metal_dark")
    steps = 5   # a flight up to the raised ground floor: the top tread is level with it (z0), 4 cm under the sill
    for k in range(steps):
        top = z0 * (steps - k) / steps
        f.box(uc - 1.10, uc + 1.10, -0.30 * (k + 1), -0.30 * k, 0.0, top, "concrete_raw")


def open_room(b: MeshBuilder, x0, z0, rng, has_floor_above: bool):
    """What a torn-open flat shows: its floor slab with a ragged edge, cross walls, a papered back wall, rebar."""
    x1 = x0 + BAY
    paper = rng.choice(("room_a", "room_b", "room_c"))
    strips = 4
    for k in range(strips):   # the slab broke off at a different depth along its width
        edge = rng.uniform(0.4, 2.6)
        sx0, sx1 = x0 + k * BAY / strips, x0 + (k + 1) * BAY / strips
        b.box((sx0, edge, z0 - 0.16), (sx1, DEPTH - 0.7, z0), "concrete_raw")
        for _ in range(rng.choice((1, 2, 2))):   # reinforcement hangs out of the break
            x = rng.uniform(sx0 + 0.05, sx1 - 0.05)
            drop = rng.uniform(0.3, 1.1)
            b.tube((x, edge + 0.05, z0 - 0.08), (x + rng.uniform(-0.2, 0.2), edge - rng.uniform(0.2, 0.6), z0 - 0.08 - drop),
                   0.012, "rebar", segments=6)
    for x in (x0, x1):   # cross walls stand almost to the facade line, so no void shows beside the room
        b.box((x - 0.08, rng.uniform(0.3, 1.3), z0), (x + 0.08, 6.0, z0 + STOREY - 0.16), paper)
    b.box((x0, 6.0, z0), (x1, 6.15, z0 + STOREY - 0.16), paper)
    b.box((x0 + 0.5, 5.97, z0), (x0 + 1.35, 6.0, z0 + 2.05), rng.choice(("frame_wood", "interior")))   # a door
    if rng.random() < 0.4:   # a slab that folded down and still hangs
        w = rng.uniform(1.2, 2.4)
        b.box_rot((x0 + BAY / 2 + rng.uniform(-0.4, 0.4), 0.9, z0 - 1.0), (w, 0.16, 2.2),
                  (rng.uniform(0.25, 0.6), 0.0, rng.uniform(-0.15, 0.15)), "concrete_raw")
    if not has_floor_above:   # the roof over the surviving back rooms
        b.box((x0, rng.uniform(4.5, 6.0), z0 + STOREY - 0.2), (x1, DEPTH - 0.05, z0 + STOREY), "bitumen")


def rubble(b: MeshBuilder, cx, cy, radius, height, rng):
    """A heap where the corner came down: a lump of fines with slabs, panel pieces, blocks and rebar on it."""
    phases = [(rng.uniform(0.5, 1.6), rng.uniform(0.5, 1.6), rng.uniform(0, 6.3)) for _ in range(5)]

    def top(x, y):
        r = math.hypot(x - cx, y - cy) / radius
        if r >= 1.0:
            return -0.29
        lump = sum(math.sin(x * fx + y * fy + ph) for fx, fy, ph in phases) / len(phases)
        return height * (1.0 - r) ** 1.1 * (0.8 + 0.25 * lump)
    cell = 0.6
    n = int(2 * radius / cell)
    b.mound(cx - radius, cy - radius, n, n, cell, top, "rubble")
    pieces = int(radius * radius * 3.0)
    for _ in range(pieces):
        ang, r = rng.uniform(0, 2 * math.pi), radius * 0.95 * math.sqrt(rng.random())
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        kind = rng.random()
        if kind < 0.45:     # floor slab pieces
            size, layer = (rng.uniform(0.7, 2.4), rng.uniform(0.5, 1.6), 0.16), "concrete_raw"
        elif kind < 0.60:   # facade panel pieces
            size, layer = (rng.uniform(1.0, 3.0), rng.uniform(0.8, 2.2), PANEL_T), rng.choice(("concrete_panel", "concrete_panel_b"))
        elif kind < 0.72:   # wall pieces with their paper still on
            size, layer = (rng.uniform(0.6, 1.8), rng.uniform(0.5, 1.4), 0.14), rng.choice(("room_a", "room_b", "room_c", "plaster"))
        else:               # blocks
            e = rng.uniform(0.2, 0.6)
            size, layer = (e, e * rng.uniform(0.6, 1.4), e * rng.uniform(0.5, 1.0)), rng.choice(("concrete_raw", "plinth"))
        tilt = 0.9 if size[0] > 1.5 else 1.4
        b.box_rot((x, y, top(x, y) + 0.5 * size[2] + rng.uniform(-0.05, 0.25)), size,
                  (rng.uniform(-tilt, tilt) * 0.5, rng.uniform(-tilt, tilt) * 0.5, rng.uniform(0, 3.14)), layer)
    for _ in range(int(radius * 3)):
        ang, r = rng.uniform(0, 2 * math.pi), radius * 0.7 * math.sqrt(rng.random())
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        z = top(x, y)
        b.tube((x, y, z - 0.1), (x + rng.uniform(-0.5, 0.5), y + rng.uniform(-0.5, 0.5), z + rng.uniform(0.3, 1.2)),
               0.012, "rebar", segments=6)


def build(bays: int, storeys: int, seed: int, burnt: float, collapse: int = 0, wear: float = 0.25):
    rng = random.Random(seed)
    b = MeshBuilder()
    length = bays * BAY + 2 * GABLE
    top = PLINTH + storeys * STOREY
    front = Facade(b, (0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
    rear = Facade(b, (length, DEPTH), (-1.0, 0.0), (0.0, -1.0))
    left = Facade(b, (0.0, DEPTH), (0.0, -1.0), (1.0, 0.0))
    right = Facade(b, (length, 0.0), (0.0, 1.0), (-1.0, 0.0))
    keep = blockplan.collapse_profile(bays, storeys, collapse, rng)
    corner_keep = keep[-1]

    def concrete():
        return rng.choice(("concrete_panel", "concrete_panel", "concrete_panel_b", "concrete_panel_c"))

    def window_state(i):
        """Windows near the collapse and a share of all others (`wear`) are damaged."""
        near = collapse and i >= bays - collapse - 2
        if rng.random() < burnt:
            return "burnt"
        if rng.random() < (0.75 if near else wear):
            return rng.choice(("open", "open", "boarded", "broken", "broken", "burnt" if near else "boarded"))
        return "whole"

    section = ["W", "L", "W", "S", "W", "L", "W"]
    kinds = [section[i % len(section)] for i in range(bays)]
    for f, is_front in ((front, True), (rear, False)):
        f.box(0.0, length, -0.03, PANEL_T, 0.0, PLINTH, "plinth")
        end_top = PLINTH + corner_keep * STOREY if is_front else top   # the front corner post falls with its bay
        f.box(0.0, GABLE, 0.0, PANEL_T, PLINTH, top if is_front else end_top, "concrete_panel")
        f.box(length - GABLE, length, 0.0, PANEL_T, PLINTH, end_top if is_front else top, "concrete_panel")
        for i in range(bays):
            u0, uc = GABLE + i * BAY, GABLE + (i + 0.5) * BAY
            kind = kinds[i] if is_front else "W"
            standing = keep[i] if is_front else storeys
            f.box(uc - 0.25, uc + 0.25, -0.035, -0.03, 0.25, 0.55, "interior")   # cellar vent
            for s in range(storeys):
                z0 = PLINTH + s * STOREY
                if s >= standing:
                    open_room(b, u0, z0, rng, has_floor_above=s + 1 < storeys)
                    continue
                f.box(u0 - 0.03, u0 + 0.03, 0.035, PANEL_T - 0.01, z0, z0 + STOREY, "sealant")   # open joints
                f.box(u0 + BAY - 0.03, u0 + BAY + 0.03, 0.035, PANEL_T - 0.01, z0, z0 + STOREY, "sealant")
                f.box(u0, u0 + BAY, 0.035, PANEL_T - 0.01, z0 - 0.03, z0 + 0.03, "sealant")
                pu0, pu1, pz0, pz1 = u0 + JOINT, u0 + BAY - JOINT, z0 + JOINT, z0 + STOREY - JOINT
                state = window_state(i) if is_front else (window_state(-99) if rng.random() < 0.5 else "whole")
                if kind == "L":
                    f.panel(pu0, pu1, pz0, pz1, (u0 + 0.35, u0 + BAY - 0.35, z0 + 0.12, z0 + 2.60), concrete())
                    loggia(f, u0, z0, rng, state=state)
                    continue
                if kind == "S":
                    if s == 0:
                        f.panel(pu0, pu1, pz0, pz1, (uc - 0.72, uc + 0.72, z0 + 0.04, z0 + 2.17), concrete())
                        entrance(f, uc, z0)
                    else:   # stair windows sit at the half landings
                        o = (uc - 0.60, uc + 0.60, z0 + 0.25, z0 + 1.25)
                        f.panel(pu0, pu1, pz0, pz1, o, concrete())
                        window(f, o, rng, frame="frame_wood", sill=False, state=state if state != "boarded" else "open")
                    continue
                w = 1.5 if is_front or rng.random() < 0.6 else 1.1
                o = (uc - w / 2, uc + w / 2, z0 + 0.90, z0 + 2.40)
                f.panel(pu0, pu1, pz0, pz1, o, concrete())
                window(f, o, rng, state=state)
                if state == "whole" and rng.random() < 0.10:
                    ac_unit(f, o[0] + 0.1, z0 + 0.20)
            if standing == storeys:   # parapet and coping, one length per bay; some coping has blown off
                e0 = 0.0 if i == 0 else u0                     # the end bays also cover the gable-wide end posts
                e1 = length if i == bays - 1 else u0 + BAY
                f.box(e0, e1, 0.0, 0.20, top, top + PARAPET - (rng.uniform(0.05, 0.25) if rng.random() < 0.12 else 0.0), "concrete_panel")
                if rng.random() > 0.15:
                    lift = rng.uniform(0.0, 0.02)
                    f.box(e0 - (0.03 if i == 0 else 0.0), e1 + 0.03 - rng.uniform(0.0, 0.03), -0.03, 0.23,
                          top + PARAPET + lift, top + PARAPET + 0.03 + lift, "metal_sill")
        for u, h in ((0.16, top if is_front else end_top), (length - 0.16, end_top if is_front else top)):   # drainpipes
            f.tube((u, 0.25, -0.09), (u, h + 0.2, -0.09), 0.055, "metal_dark")
            for z in range(2, int(h), 3):
                f.box(u - 0.08, u + 0.08, -0.10, 0.0, z, z + 0.04, "metal_dark")

    cols = 3
    gw = DEPTH / cols
    for g, torn in ((left, False), (right, collapse > 0)):   # gable ends: three panels across, a joint per storey
        g.box(0.0, DEPTH, -0.03, GABLE, 0.0, PLINTH, "plinth")
        for c in range(cols):   # on the torn gable, column 0 is the street side
            stands = min(storeys, corner_keep + 2 * c + (0 if c < 2 else storeys)) if torn else storeys
            for s in range(stands):
                z0 = PLINTH + s * STOREY
                g.box(c * gw, (c + 1) * gw, 0.04, GABLE, z0, z0 + STOREY, "sealant")
                g.box(c * gw + JOINT, (c + 1) * gw - JOINT, 0.0, 0.05, z0 + JOINT, z0 + STOREY - JOINT, concrete())
            if stands == storeys:
                g.box(c * gw, (c + 1) * gw, 0.0, 0.20, top, top + PARAPET, "concrete_panel")
                g.box(c * gw - 0.03, (c + 1) * gw + 0.03, -0.03, 0.23, top + PARAPET, top + PARAPET + 0.03, "metal_sill")

    whole = [i for i in range(bays) if keep[i] == storeys]   # one roof slab over the bays that still stand
    b.box((0.05 if whole[0] == 0 else GABLE + whole[0] * BAY, 0.05, top - 0.20),
          (length - 0.05 if whole[-1] == bays - 1 else GABLE + (whole[-1] + 1) * BAY, DEPTH - 0.05, top), "bitumen")
    for i, kind in enumerate(kinds):
        u0, uc = GABLE + i * BAY, GABLE + (i + 0.5) * BAY
        b.box((u0, RECESS + 0.25, PLINTH), (u0 + BAY, DEPTH - 0.70, PLINTH + keep[i] * STOREY - 0.2), "interior")   # dark core
        if keep[i] < storeys:
            continue
        if kind == "S":   # stair and lift head-house
            b.box((uc - 1.7, 1.2, top), (uc + 1.7, 6.6, top + 2.6), "concrete_raw")
            b.box((uc - 1.8, 1.1, top + 2.6), (uc + 1.8, 6.7, top + 2.72), "bitumen")
            b.box((uc - 0.45, 6.6, top + 0.05), (uc + 0.45, 6.64, top + 2.0), "metal_door")
            b.tube((uc + 1.2, 3.0, top + 2.7), (uc + 1.2, 3.0, top + 6.2), 0.03, "metal_dark")
            for z in (5.2, 5.7):
                b.tube((uc + 0.5, 3.0, top + z), (uc + 1.9, 3.0, top + z), 0.012, "metal_dark")
        else:              # kitchen and bathroom vent stacks
            y = DEPTH - rng.uniform(2.2, 3.4)
            b.box((uc - 0.30, y, top), (uc + 0.30, y + 0.6, top + 0.75), "concrete_raw")
            b.box((uc - 0.38, y - 0.08, top + 0.85), (uc + 0.38, y + 0.68, top + 0.90), "metal_sill")
            for dx, dy in ((-0.28, 0.02), (0.24, 0.02), (-0.28, 0.54), (0.24, 0.54)):
                b.box((uc + dx, y + dy, top + 0.75), (uc + dx + 0.04, y + dy + 0.04, top + 0.85), "metal_dark")

    if collapse:
        fallen = sum(storeys - k for k in keep)
        rubble(b, length - collapse * BAY * 0.5, -2.0, 6.0 + 1.3 * fallen ** 0.5, 2.0 + 0.9 * fallen ** 0.5, rng)

    for v in b.bm.verts:   # pivot at the base centre
        v.co.x -= length / 2
        v.co.y -= DEPTH / 2
    return b, (length, DEPTH, top + PARAPET)


def bake_textures(obj, folder: pathlib.Path, mask_png: pathlib.Path, size: int):
    """Hand-off textures on the mask UV: bc (albedo with dirt and wear), n (tangent, OpenGL), orm, masks."""
    scene = bpy.context.scene
    scene.cycles.samples = 4
    assetlib.select_only(obj)
    images = {}
    for key in ("bc", "n", "rough"):
        img = bpy.data.images.new(key, size, size, alpha=False)
        if key != "bc":
            img.colorspace_settings.name = "Non-Color"
        for slot in obj.material_slots:
            nt = slot.material.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name, node.image = "bake_target", img
            nt.nodes.active = node
        if key == "bc":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_clear=True)
        else:
            bpy.ops.object.bake(type="NORMAL" if key == "n" else "ROUGHNESS", use_clear=True)
        images[key] = img
    for slot in obj.material_slots:
        nt = slot.material.node_tree
        nt.nodes.remove(nt.nodes["bake_target"])
    import numpy as np
    aeg = bpy.data.images.load(str(mask_png))
    aeg.colorspace_settings.name = "Non-Color"
    aeg.scale(size, size)
    m = assetlib._pixels(aeg)
    rough = assetlib._pixels(images["rough"])

    def save(name, rgba, data=True):
        img = bpy.data.images.new(name, size, size, alpha=False)
        if data:
            img.colorspace_settings.name = "Non-Color"
        img.pixels.foreach_set(rgba.astype(np.float32).ravel())
        img.filepath_raw, img.file_format = str(folder / f"{name}.png"), "PNG"
        img.save()
    orm = np.ones_like(m)
    orm[:, :, 0], orm[:, :, 1], orm[:, :, 2] = m[:, :, 0], rough[:, :, 0], 0.0
    save("orm", orm)
    masks = np.ones_like(m)   # hand-off convention: R = wear, G = dirt, B = wetness (none yet)
    masks[:, :, 0] = m[:, :, 1]
    masks[:, :, 1] = np.clip((1.0 - m[:, :, 0]) * 1.5 + m[:, :, 2], 0.0, 1.0)
    masks[:, :, 2] = 0.0
    save("masks", masks)
    for key, name in (("bc", "bc"), ("n", "n")):
        images[key].filepath_raw, images[key].file_format = str(folder / f"{name}.png"), "PNG"
        images[key].save()


def export_fbx(obj, path: pathlib.Path):
    assetlib.select_only(obj)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, axis_forward="-Y", axis_up="Z",
                             apply_unit_scale=True, mesh_smooth_type="FACE", bake_anim=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="panel_block_a")
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--bays", type=int, default=14)
    ap.add_argument("--storeys", type=int, default=9)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--burnt", type=float, default=0.0, help="share of flats burnt out, 0..1")
    ap.add_argument("--collapse", type=int, default=0, help="bays at the +X end whose front has come down")
    ap.add_argument("--wear", type=float, default=0.25, help="share of other windows broken, open or boarded")
    ap.add_argument("--place", default="")
    ap.add_argument("--mask-size", type=int, default=4096, choices=(1024, 2048, 4096, 8192))
    ap.add_argument("--no-bake", action="store_true", help="geometry and previews only (fast iteration)")
    ap.add_argument("--preview", type=pathlib.Path)
    ap.add_argument("--cc0", type=pathlib.Path, default=pathlib.Path("D:/Tools/cc0/ambientcg"))
    ap.add_argument("--hdri", type=pathlib.Path,
                    default=pathlib.Path("D:/Tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr"))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not (1 <= a.bays <= 40 and 1 <= a.storeys <= 16 and 0.0 <= a.burnt <= 1.0 and 0.0 <= a.wear <= 1.0
            and 0 <= a.collapse < a.bays):
        raise SystemExit("--bays 1..40, --storeys 1..16, --burnt 0..1, --wear 0..1, --collapse 0..bays-1")
    handoff.check_id(a.id)
    place = handoff.parse_place(a.place)

    assetlib.reset_scene()
    clock = assetlib.Timer()
    b, size = build(a.bays, a.storeys, a.seed, a.burnt, a.collapse, a.wear)
    obj = b.finish(a.id)
    folder = a.out / a.id
    folder.mkdir(parents=True, exist_ok=True)
    mask_png = None
    if not a.no_bake:
        assetlib.unwrap_mask_uv(obj, skip_layers=("interior",))
        clock.lap("unwrap")
    assetlib.bevel(obj)
    clock.lap("build + bevel")
    if not a.no_bake:
        mask_png = assetlib.bake_masks(obj, folder / "masks_aeg.png", size=a.mask_size)
        clock.lap("mask bake")
    for layer in LAYERS:
        assetlib.layer_material(layer, mask_png, a.cc0)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"[kit] {a.id}: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} m, {tris} triangles, "
          f"{len(obj.material_slots)} layers")

    if a.preview:
        assetlib.setup_look(a.hdri, GROUND, a.cc0)
        h = size[2]
        assetlib.render(a.preview / f"{a.id}_rts.png", (55.0, -105.0, 95.0), (0.0, 0.0, h * 0.45), lens_mm=60.0)
        assetlib.render(a.preview / f"{a.id}_close.png", (9.0, -16.0, 5.0), (-2.0, 0.0, 7.5), lens_mm=24.0)
        bpy.data.objects.remove(bpy.data.objects["ground"])
        clock.lap("previews")

    if a.no_bake:
        return
    bake_textures(obj, folder, mask_png, a.mask_size)
    clock.lap("texture bake")
    export_fbx(obj, folder / f"{a.id}.fbx")
    assetlib.export(obj, LAYERS, mask_png, folder, extra={"front": "-Y (entrances)", "pivot": "base_centre"})
    lod = obj.copy()
    lod.data = obj.data.copy()
    lod.name = f"{a.id}_lod1"
    bpy.context.scene.collection.objects.link(lod)
    dec = lod.modifiers.new("lod", "DECIMATE")
    dec.ratio = 0.25
    assetlib.select_only(lod)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    export_fbx(lod, folder / f"{a.id}_lod1.fbx")

    rel = lambda n: f"{a.id}/{n}"
    files = [f"{a.id}.fbx", f"{a.id}_lod1.fbx", "bc.png", "n.png", "orm.png", "masks.png"]
    entry = {
        "id": a.id, "mesh": rel(files[0]), "lods": [rel(files[1])], "units": "m", "up": "Z", "forward": "+X",
        "pivot": "base_centre", "size_m": [round(v, 2) for v in size], "long_side": "x", "entrances_face": "-Y",
        "textures": {"base_color": rel("bc.png"), "normal": rel("n.png"), "orm": rel("orm.png"),
                     "masks": rel("masks.png")},
        "layers_manifest": rel(f"{a.id}.json"), "collision": "box", "place": [],
        "sha256": {rel(n): hashlib.sha256((folder / n).read_bytes()).hexdigest() for n in files},
    }
    if place:
        entry["place"] = [place]
    handoff.update_manifest(a.out, entry)
    print(f"[kit] wrote {folder} and {a.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
