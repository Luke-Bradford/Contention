"""Renders published or staged assets standing at their places on a stand-in of the look-dev street (#541).

A prop is judged where it stands, not alone on a plane: this puts every asset of one or more manifests at its
place[] on the street's road, pavements and verge, and renders the street shots' three cameras for the compare
sheet. It is a preview in Blender, not the game: no fog, no grade, no trees, no weeds.

    blender -b --python-exit-code 1 -P tools/art/pipeline/street_preview.py -- --assets D:/Contention/work/462-assets
        --assets D:/Contention/work/541/staging --out D:/Contention/work/541/v1 [--skip panel_block_b] [--samples 48]

--assets may be given several times; an id found in a later folder replaces the same id from an earlier one. A
building (an asset with a layers_manifest and more than BIG_M metres across) is shown by its first LOD. Every
asset wears its baked hand-off textures (bc, n, orm), so this also shows what the baked material will look like.
The street's sizes are the ones in tools/unreal/setup_street_map.py (ROAD_HALF, PAVE, KERB, ROAD_TOP,
ROAD_MID_Y, ROAD_LENGTH); the cameras follow tools/unreal/run_street_shots.ps1.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import assetlib  # noqa: E402
import handoff  # noqa: E402
import propplan  # noqa: E402
from assetlib import Layer, MeshBuilder  # noqa: E402

ROAD_HALF, PAVE, KERB_TOP = 4.5, 2.5, 0.02
ROAD_S, ROAD_N = -60.0, 180.0
BIG_M = 30.0
GROUND = [
    (Layer("pv_road", "Asphalt031", (0.38, 0.38, 0.39), 4.0, roughness=0.55), (-ROAD_HALF, ROAD_S, ROAD_HALF, ROAD_N), propplan.ROAD_TOP_M),
    (Layer("pv_pave", "PavingStones151", (0.50, 0.49, 0.47), 2.0), (-ROAD_HALF - PAVE, ROAD_S, -ROAD_HALF, ROAD_N), KERB_TOP),
    (Layer("pv_pave", "PavingStones151", (0.50, 0.49, 0.47), 2.0), (ROAD_HALF, ROAD_S, ROAD_HALF + PAVE, ROAD_N), KERB_TOP),
    (Layer("pv_verge", "Grass004", (0.34, 0.33, 0.29), 4.0, dirt=0.0), (-350.0, -290.0, -ROAD_HALF - PAVE, 410.0), 0.0),
    (Layer("pv_verge", "Grass004", (0.34, 0.33, 0.29), 4.0, dirt=0.0), (ROAD_HALF + PAVE, -290.0, 350.0, 410.0), 0.0),
    (Layer("pv_verge", "Grass004", (0.34, 0.33, 0.29), 4.0, dirt=0.0), (-ROAD_HALF - PAVE, -290.0, ROAD_HALF + PAVE, ROAD_S), 0.0),
    (Layer("pv_verge", "Grass004", (0.34, 0.33, 0.29), 4.0, dirt=0.0), (-ROAD_HALF - PAVE, ROAD_N, ROAD_HALF + PAVE, 410.0), 0.0),
]
# (name, eye, target, lens mm). The first three are the street shots' views, each looking north up the street: the
# concept frame's camera (26 m up), the RTS preset (150 m away at -48 degrees) and the close shot 5 m up. The rest
# stand a few metres from one kind of prop, at about head height.
RTS_M, RTS_PITCH = 150.0, math.radians(48.0)
CAMERAS = [
    ("concept", (0.0, -44.0, 26.0), (0.0, 90.0, 0.0), 45.0),
    ("rts150", (0.0, 70.0 - RTS_M * math.cos(RTS_PITCH), RTS_M * math.sin(RTS_PITCH)), (0.0, 70.0, 0.0), 60.0),
    ("close5", (0.0, 11.6, 5.0), (0.0, 40.0, 0.0), 30.0),
    ("barriers", (-1.5, 24.5, 2.2), (1.2, 33.0, 0.2), 35.0),
    ("wall", (-1.0, 12.0, 2.6), (-8.2, 25.0, 1.0), 30.0),
    ("mesh_fence", (1.5, 62.0, 2.4), (7.6, 74.0, 0.8), 30.0),
    ("picket_fence", (2.0, 22.0, 2.2), (7.6, 31.0, 0.6), 30.0),
]


def baked_material(name: str, folder: pathlib.Path, textures: dict):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def image(key, data):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(folder / textures[key]), check_existing=True)
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        return node
    nt.links.new(image("base_color", False).outputs["Color"], bsdf.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(image("orm", True).outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    normal = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(image("normal", True).outputs["Color"], normal.inputs["Color"])
    nt.links.new(normal.outputs[0], bsdf.inputs["Normal"])
    return m


def import_asset(root: pathlib.Path, entry: dict):
    big = "layers_manifest" in entry and max(entry.get("size_m", [0.0])) > BIG_M and entry.get("lods")
    mesh = root / (entry["lods"][0] if big else entry["mesh"])
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=str(mesh))
    made = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if len(made) != 1:
        raise SystemExit(f"{mesh}: expected one mesh, got {len(made)}")
    obj = made[0]
    material = baked_material(f"baked_{entry['id']}", root, entry["textures"])
    for i in range(len(obj.material_slots)):
        obj.material_slots[i].material = material
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=pathlib.Path, action="append", required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--skip", action="append", default=[])
    ap.add_argument("--samples", type=int, default=48, choices=range(1, 513), metavar="1..512")
    ap.add_argument("--shot", action="append", default=[], choices=[c[0] for c in CAMERAS],
                    help="render only this shot (repeatable); all of them when not given")
    ap.add_argument("--cc0", type=pathlib.Path, default=pathlib.Path("D:/Contention/tools/cc0/ambientcg"))
    ap.add_argument("--hdri", type=pathlib.Path,
                    default=pathlib.Path("D:/Contention/tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr"))
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    entries = {}
    for root in a.assets:   # everything is read and checked before the scene is touched
        try:
            listed = json.loads((root / "manifest.json").read_text(encoding="utf-8"))["assets"]
        except (OSError, ValueError, KeyError) as e:
            raise SystemExit(f"street_preview: no usable manifest in {root}: {e}")
        for entry in listed:
            handoff.check_id(entry["id"])
            entries[entry["id"]] = (root, entry)
    for name in a.skip:
        if entries.pop(name, None) is None:
            raise SystemExit(f"street_preview: --skip {name!r} is in no manifest")
    if not a.hdri.is_file():
        raise SystemExit(f"street_preview: no sky at {a.hdri}")

    assetlib.reset_scene()
    clock = assetlib.Timer()
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(a.hdri))
    world.node_tree.links.new(env.outputs["Color"], world.node_tree.nodes["Background"].inputs["Color"])
    b = MeshBuilder()
    for layer, (x0, y0, x1, y1), top in GROUND:
        b.box((x0, y0, top - 1.0), (x1, y1, top), layer.name)
        assetlib.layer_material(layer, None, a.cc0)
    b.finish("street_ground")

    placed = 0
    for name, (root, entry) in sorted(entries.items()):
        if not entry.get("place"):
            continue
        obj = import_asset(root, entry)
        for n, p in enumerate(entry["place"]):
            inst = obj if n == 0 else obj.copy()   # linked copies share the mesh
            if n:
                bpy.context.scene.collection.objects.link(inst)
            inst.location = (p["x"], p["y"], 0.0)
            inst.rotation_euler = (0.0, 0.0, math.radians(p["yaw_deg"]))
            placed += 1
    clock.lap(f"{placed} placed")
    for name, eye, target, lens in CAMERAS:
        if a.shot and name not in a.shot:
            continue
        assetlib.render(a.out / f"street_{name}.png", eye, target, lens_mm=lens, samples=a.samples)
        clock.lap(name)


if __name__ == "__main__":
    main()
