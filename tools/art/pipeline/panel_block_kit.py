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
import json
import math
import os
import pathlib
import random
import re
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import assetlib  # noqa: E402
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
    Layer("concrete_panel_b", "Concrete034", (0.70, 0.69, 0.66), 2.5, dirt=0.85, wear=0.30),   # panels were cast in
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


def window(f: Facade, o, rng, d=0.0, frame=None, burnt=False, sill=True, backing=True):
    """Frame, mullion, glass, sill and what shows behind, in the opening o = (u0, u1, z0, z1) of a panel at depth d."""
    u0, u1, z0, z1 = o
    t = 0.06
    frame = frame or ("frame_wood" if rng.random() < 0.45 else "frame_white")
    if backing:
        f.box(u0 - 0.15, u1 + 0.15, d + 0.60, d + 0.63, z0 - 0.15, z1 + 0.15, "interior")
    if sill:
        f.box(u0 - 0.04, u1 + 0.04, d - 0.04, d + 0.13, z0 - 0.035, z0, "metal_sill")
    if burnt:   # the fire took the glass and most of the joinery
        f.box(u0, u0 + t, d + 0.13, d + 0.20, z0, z0 + (z1 - z0) * rng.uniform(0.3, 0.8), frame)
        return
    for a, c in ((u0, u0 + t), (u1 - t, u1)):
        f.box(a, c, d + 0.13, d + 0.20, z0, z1, frame)
    for a, c in ((z0, z0 + t), (z1 - t, z1)):
        f.box(u0 + t, u1 - t, d + 0.13, d + 0.20, a, c, frame)
    w = u1 - u0
    if w > 1.0:
        m = u0 + w * (0.62 if rng.random() < 0.5 else 0.38)
        f.box(m - t / 2, m + t / 2, d + 0.135, d + 0.195, z0 + t, z1 - t, frame)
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


def loggia(f: Facade, u0, z0, rng):
    a0, a1 = u0 + 0.35, u0 + BAY - 0.35
    f.box(a0 - 0.10, a0, PANEL_T, RECESS, z0, z0 + STOREY, "plaster")
    f.box(a1, a1 + 0.10, PANEL_T, RECESS, z0, z0 + STOREY, "plaster")
    back = (a0 + 0.45, a1 - 0.45, z0 + 0.85, z0 + 2.30)
    f.panel(a0 - 0.10, a1 + 0.10, z0, z0 + STOREY, back, "plaster", d0=RECESS, d1=RECESS + 0.2)
    window(f, back, rng, d=RECESS, sill=False)
    f.box(a0, a1, PANEL_T, RECESS, z0, z0 + 0.12, "concrete_raw")                 # floor inside
    f.box(a0 - 0.05, a1 + 0.05, -0.14, 0.0, z0 - 0.06, z0 + 0.12, "concrete_raw")   # slab edge, proud of the wall
    paint = rng.choice(("parapet_a", "parapet_b", "parapet_c", "concrete_panel", "concrete_panel"))
    f.box(a0 + 0.02, a1 - 0.02, -0.11, -0.04, z0 + 0.15, z0 + 1.05, paint)
    f.tube((a0, z0 + 1.10, -0.075), (a1, z0 + 1.10, -0.075), 0.02, "metal_dark")
    for u in (a0 + 0.03, (a0 + a1) / 2, a1 - 0.03):
        f.tube((u, z0 + 0.12, -0.02), (u, z0 + 1.10, -0.075), 0.015, "metal_dark")
    if rng.random() < 0.3:   # glazed in by the tenant, each one differently
        frame = rng.choice(("frame_wood", "frame_white"))
        n = rng.choice((3, 4))
        step = (a1 - a0) / n
        for k in range(n + 1):
            u = a0 + k * step
            f.box(max(a0, u - 0.03), min(a1, u + 0.03), -0.10, -0.05, z0 + 1.05, z0 + 2.55, frame)
        f.box(a0, a1, -0.10, -0.05, z0 + 2.50, z0 + 2.58, frame)
        f.box(a0, a1, -0.08, -0.072, z0 + 1.05, z0 + 2.50, "glass")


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


def build(bays: int, storeys: int, seed: int, burnt: float):
    rng = random.Random(seed)
    b = MeshBuilder()
    length = bays * BAY + 2 * GABLE
    top = PLINTH + storeys * STOREY
    front = Facade(b, (0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
    rear = Facade(b, (length, DEPTH), (-1.0, 0.0), (0.0, -1.0))
    left = Facade(b, (0.0, DEPTH), (0.0, -1.0), (1.0, 0.0))
    right = Facade(b, (length, 0.0), (0.0, 1.0), (-1.0, 0.0))

    def concrete():
        return rng.choice(("concrete_panel", "concrete_panel", "concrete_panel_b", "concrete_panel_c"))

    section = ["W", "L", "W", "S", "W", "L", "W"]
    kinds = [section[i % len(section)] for i in range(bays)]
    for f, is_front in ((front, True), (rear, False)):
        f.box(0.0, length, -0.03, PANEL_T, 0.0, PLINTH, "plinth")
        f.box(0.0, GABLE, 0.0, PANEL_T, PLINTH, top, "concrete_panel")
        f.box(length - GABLE, length, 0.0, PANEL_T, PLINTH, top, "concrete_panel")
        for i in range(bays + 1):   # sealant shows in the open joints
            u = GABLE + i * BAY
            f.box(u - 0.03, u + 0.03, 0.035, PANEL_T - 0.01, PLINTH, top, "sealant")
        for s in range(storeys + 1):
            z = PLINTH + s * STOREY
            f.box(GABLE, length - GABLE, 0.035, PANEL_T - 0.01, z - 0.03, min(top, z + 0.03), "sealant")
        for i in range(bays):
            u0, uc = GABLE + i * BAY, GABLE + (i + 0.5) * BAY
            kind = kinds[i] if is_front else "W"
            f.box(uc - 0.25, uc + 0.25, -0.035, -0.03, 0.25, 0.55, "interior")   # cellar vent
            for s in range(storeys):
                z0 = PLINTH + s * STOREY
                pu0, pu1, pz0, pz1 = u0 + JOINT, u0 + BAY - JOINT, z0 + JOINT, z0 + STOREY - JOINT
                if kind == "L":
                    f.panel(pu0, pu1, pz0, pz1, (u0 + 0.35, u0 + BAY - 0.35, z0 + 0.12, z0 + 2.60), concrete())
                    loggia(f, u0, z0, rng)
                    continue
                if kind == "S":
                    if s == 0:
                        f.panel(pu0, pu1, pz0, pz1, (uc - 0.72, uc + 0.72, z0 + 0.04, z0 + 2.17), concrete())
                        entrance(f, uc, z0)
                    else:   # stair windows sit at the half landings
                        o = (uc - 0.60, uc + 0.60, z0 + 0.25, z0 + 1.25)
                        f.panel(pu0, pu1, pz0, pz1, o, concrete())
                        window(f, o, rng, frame="frame_wood", sill=False)
                    continue
                w = 1.5 if is_front or rng.random() < 0.6 else 1.1
                o = (uc - w / 2, uc + w / 2, z0 + 0.90, z0 + 2.40)
                f.panel(pu0, pu1, pz0, pz1, o, concrete())
                window(f, o, rng, burnt=rng.random() < burnt)
                if rng.random() < 0.10:
                    ac_unit(f, o[0] + 0.1, z0 + 0.20)
        f.box(0.0, length, 0.0, 0.20, top, top + PARAPET, "concrete_panel")
        f.box(-0.03, length + 0.03, -0.03, 0.23, top + PARAPET, top + PARAPET + 0.03, "metal_sill")
        for u in (0.16, length - 0.16):   # drainpipes at the corners
            f.tube((u, 0.25, -0.09), (u, top + 0.2, -0.09), 0.055, "metal_dark")
            for z in range(2, int(top), 3):
                f.box(u - 0.08, u + 0.08, -0.10, 0.0, z, z + 0.04, "metal_dark")

    cols = 3
    gw = DEPTH / cols
    for g in (left, right):   # blank gable ends: three panels across, one joint per storey
        g.box(0.0, DEPTH, -0.03, GABLE, 0.0, PLINTH, "plinth")
        g.box(0.0, DEPTH, 0.04, GABLE, PLINTH, top, "sealant")
        for c in range(cols):
            for s in range(storeys):
                z0 = PLINTH + s * STOREY
                g.box(c * gw + JOINT, (c + 1) * gw - JOINT, 0.0, 0.05, z0 + JOINT, z0 + STOREY - JOINT, concrete())
        g.box(0.0, DEPTH, 0.0, 0.20, top, top + PARAPET, "concrete_panel")
        g.box(-0.03, DEPTH + 0.03, -0.03, 0.23, top + PARAPET, top + PARAPET + 0.03, "metal_sill")

    b.box((GABLE, RECESS + 0.25, PLINTH), (length - GABLE, DEPTH - 0.70, top - 0.2), "interior")   # dark core
    b.box((0.05, 0.05, top - 0.20), (length - 0.05, DEPTH - 0.05, top), "bitumen")
    for i, kind in enumerate(kinds):
        uc = GABLE + (i + 0.5) * BAY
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


def update_manifest(root: pathlib.Path, entry: dict):
    path = root / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "assets": []}
    data["assets"] = [a for a in data["assets"] if a.get("id") != entry["id"]] + [entry]
    tmp = path.with_suffix(".json.tmp")   # the Unreal importer reads this file: never leave it half written
    tmp.write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
    os.replace(tmp, path)


def parse_place(text: str):
    """'x,y,yaw_deg' in sim metres and degrees, or '' for no placement. Checked before anything is built."""
    if not text:
        return None
    parts = text.split(",")
    try:
        values = [float(v) for v in parts]
    except ValueError:
        values = []
    if len(parts) != 3 or len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise SystemExit(f"--place {text!r}: want three finite numbers, x,y,yaw_deg")
    return {"x": values[0], "y": values[1], "yaw_deg": values[2]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="panel_block_a")
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--bays", type=int, default=14)
    ap.add_argument("--storeys", type=int, default=9)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--burnt", type=float, default=0.0)
    ap.add_argument("--place", default="")
    ap.add_argument("--mask-size", type=int, default=4096, choices=(1024, 2048, 4096, 8192))
    ap.add_argument("--no-bake", action="store_true", help="geometry and previews only (fast iteration)")
    ap.add_argument("--preview", type=pathlib.Path)
    ap.add_argument("--cc0", type=pathlib.Path, default=pathlib.Path("D:/Tools/cc0/ambientcg"))
    ap.add_argument("--hdri", type=pathlib.Path,
                    default=pathlib.Path("D:/Tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr"))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not (1 <= a.bays <= 40 and 1 <= a.storeys <= 16 and 0.0 <= a.burnt <= 1.0):
        raise SystemExit("--bays 1..40, --storeys 1..16, --burnt 0..1")
    if not re.fullmatch(r"[A-Za-z0-9_]+", a.id):
        raise SystemExit("--id: ASCII letters, digits and _ only (it becomes a folder name)")
    place = parse_place(a.place)

    assetlib.reset_scene()
    clock = assetlib.Timer()
    b, size = build(a.bays, a.storeys, a.seed, a.burnt)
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
    update_manifest(a.out, entry)
    print(f"[kit] wrote {folder} and {a.out / 'manifest.json'}")


if __name__ == "__main__":
    main()
