"""Game-ready soldiers for the slice factions (#360, ADR-0010 Track A), built in Blender by script and exported as FBX for
tools/unreal/setup_units.py (CLAUDE.md rule 5: assets made by script, never committed; ADR-0009).

Run with Blender 5.x and MPFB + the MakeHuman system asset pack (CC0) installed (~1 min):
    python tools/art/camo.py --out Saved/Units/camo
    blender -b -P tools/unreal/soldier_meshes.py -- --out Saved/Units --camo Saved/Units/camo [--factions adc,edp]
        [--variants 2] [--seed 7]

The look-dev kit in tools/art/soldier/soldier.py (MPFB body, CC0 field-jacket suit and boots, scripted helmet, vest,
pouches and ID marking per faction) is reused as is; this script only makes it cheap to draw:
  * every part (body, suit, boots, gear) joins one skinned mesh: gear is weighted 100% to the bone soldier.py parented it
    to, so the whole man is one skeletal mesh component and one draw call;
  * one material slot ("soldier"): each part's colour is baked into the vertex colour (sRGB) and the alpha says "faction
    camouflage here" (1) or "use the vertex colour" (0). M_Unit in Unreal tiles the camo texture over UVs that are
    box-projected here in metres (like soldier.py's vest);
  * the rifle is left out of the body and exported on its own (rifle_<faction>.fbx, muzzle along +X, grip at the
    origin) so the game can hang it on the hand bone of whatever pose the animation is in.
Outputs: <out>/soldier_<faction>_<n>.fbx (n = 0..variants-1: different builds, faces and skin tones), rifle_<faction>.fbx
and soldiers_game.json (triangle counts, for the budget). Deterministic for a seed.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix, Vector

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "art" / "soldier"))
import soldier as kit  # noqa: E402  (tools/art/soldier/soldier.py; Blender does not add it to sys.path)

# Skin tones (linear) by the body's dominant ancestry: a flat colour reads at RTS distance; faces are not the point.
SKIN = {"caucasian": (0.52, 0.36, 0.28), "asian": (0.50, 0.36, 0.24), "african": (0.17, 0.10, 0.065)}
EYES = (0.30, 0.30, 0.28)
CAMO_MARK = "_camo"  # soldier.py loads <faction>_camo.png for every camouflaged surface


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--camo", required=True, help="folder with <faction>_camo.png from tools/art/camo.py")
    ap.add_argument("--factions", default="adc,edp")
    ap.add_argument("--variants", type=int, default=2)
    ap.add_argument("--seed", type=int, default=7)
    return ap.parse_args(argv)


def material_colour(mat, skin) -> tuple[tuple, float]:
    """(linear rgb, camo flag) for one of soldier.py's materials."""
    if mat is None or not mat.use_nodes:
        return (0.2, 0.2, 0.2), 0.0
    nodes = mat.node_tree.nodes
    if any(n.type == "TEX_IMAGE" and n.image and CAMO_MARK in n.image.name for n in nodes):
        return (1.0, 1.0, 1.0), 1.0
    rgb = next((n for n in nodes if n.type == "RGB"), None)  # retexture_clothes(solid=...): boots, plain uniforms
    if rgb is not None:
        return tuple(rgb.outputs[0].default_value[:3]), 0.0
    mix = next((n for n in nodes if n.type == "MIX" and not n.inputs[6].is_linked), None)  # mat_solid
    if mix is not None:
        return tuple(mix.inputs[6].default_value[:3]), 0.0
    return skin, 0.0


def bake_colours(ob, skin, flat=None) -> None:
    """Per-face-corner colour from each face's material (or `flat` for the whole object); alpha 1 where the faction
    camo goes."""
    me = ob.data
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    cols = [(flat, 0.0)] if flat else [material_colour(s.material, skin) for s in ob.material_slots]
    cols = cols or [((0.2, 0.2, 0.2), 0.0)]
    for poly in me.polygons:
        (r, g, b), camo = cols[min(poly.material_index, len(cols) - 1)]
        for li in poly.loop_indices:
            attr.data[li].color = (r, g, b, camo)


def apply_modifiers(ob, keep_armature: bool) -> None:
    bpy.context.view_layer.objects.active = ob
    if ob.data.shape_keys:  # MPFB's body shape (build, height, face) lives in shape keys: freeze it
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    for m in list(ob.modifiers):
        if m.type == "ARMATURE" and keep_armature:
            continue
        if not m.show_viewport:
            ob.modifiers.remove(m)
            continue
        bpy.ops.object.modifier_apply(modifier=m.name)


def rigid_to_bone(ob, rig, bone: str) -> None:
    """A bone-parented gear object becomes a mesh skinned 100% to that bone (same place in the rest pose)."""
    mw = ob.matrix_world.copy()
    ob.parent = None
    ob.matrix_world = mw
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    ob.parent = rig
    ob.matrix_parent_inverse = rig.matrix_world.inverted()
    mod = ob.modifiers.new("rig", "ARMATURE")
    mod.object = rig


def box_uvs(ob) -> None:
    """One UV map in metres, box-projected along each face's dominant axis: the camo texture tiles over it (Unreal's
    material scales it), so garment UVs, seams and the gear's missing UVs do not matter."""
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv = me.uv_layers.new(name="UVMap")
    mw = ob.matrix_world  # MPFB bodies carry an object scale: project in world metres
    world = [mw @ v.co for v in me.vertices]
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for li in poly.loop_indices:
            co = world[me.loops[li].vertex_index]
            uv.data[li].uv = (co[u], co[v])


def only_colour(ob) -> None:
    """Keep only the baked "Col" attribute and make it the active one: the FBX exporter writes the active colours."""
    me = ob.data
    for ca in list(me.color_attributes):
        if ca.name != "Col":
            me.color_attributes.remove(ca)
    col = me.color_attributes["Col"]
    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = list(me.color_attributes).index(col)


def tri_count(ob) -> int:
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def export_rifle(gun, path: pathlib.Path, kind: str) -> int:
    """The rifle alone: muzzle along +X, firing-hand grip at the origin, Z up (soldier.py builds it along +Y)."""
    bpy.context.view_layer.objects.active = gun
    gun.parent = None
    gun.matrix_world = Matrix.Identity(4)
    apply_modifiers(gun, keep_armature=False)
    _, grip, _ = kit.grips(kind)
    me = gun.data
    me.transform(Matrix.Translation(-Vector(grip)))
    me.transform(Matrix.Rotation(math.radians(-90), 4, "Z"))  # +Y -> +X
    bake_colours(gun, (0.2, 0.2, 0.2))
    only_colour(gun)
    me.materials.clear()
    me.materials.append(bpy.data.materials.new("rifle"))
    bpy.ops.object.select_all(action="DESELECT")
    gun.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             colors_type="SRGB", mesh_smooth_type="FACE", bake_anim=False)
    return tri_count(gun)


def build(fid: str, faction: dict, camo_dir: pathlib.Path, seed: int, variant: int, out: pathlib.Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(f"{seed}:{fid}:{variant}")
    peek = random.Random()
    peek.setstate(rng.getstate())
    race_mix = kit.bodylib.soldier_macros(peek, False)["race"]  # what build_soldier draws first from the same rng
    race = max(race_mix, key=race_mix.get)
    skin = SKIN[race]
    rig, body, suit, boots, gear, _ = kit.build_soldier(fid, faction, None, rng, camo_dir)
    rec = {"faction": fid, "variant": variant}
    gun = next(g for g in gear if g.name.endswith("rifle"))
    gear = [g for g in gear if g is not gun]
    if variant == 0:
        rec["rifle_tris"] = export_rifle(gun, out / f"rifle_{fid}.fbx", kit.KIT[fid]["rifle"])
    bpy.data.objects.remove(gun)

    # Body, suit, boots, eyes: skinned by MPFB already (eyebrows are alpha cards: drop them).
    skinned = [o for o in rig.children_recursive if o.type == "MESH" and o not in gear]
    for o in list(skinned):
        if "eyebrow" in o.name.lower():
            bpy.data.objects.remove(o)
            skinned.remove(o)
    for o in skinned:
        apply_modifiers(o, keep_armature=True)
        flat = skin if o is body else EYES if "eye" in o.name.lower() else None
        bake_colours(o, skin, flat)
    for g in gear:
        bone = kit.bone_for(g.name.split("_", 1)[1] if g.name.startswith(fid + "_") else g.name)
        apply_modifiers(g, keep_armature=False)
        bake_colours(g, skin)
        rigid_to_bone(g, rig, bone)
    parts = skinned + gear
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    man = bpy.context.view_layer.objects.active
    man.name = f"soldier_{fid}"
    me = man.data
    me.materials.clear()
    me.materials.append(bpy.data.materials.new("soldier"))
    for p in me.polygons:
        p.material_index = 0
    box_uvs(man)
    only_colour(man)
    # keep exactly one armature modifier (each joined part brought its own)
    mods = [m for m in man.modifiers if m.type == "ARMATURE"]
    for m in mods[1:]:
        man.modifiers.remove(m)
    for o in list(bpy.context.scene.objects):  # IK helpers or empties soldier.py left behind
        if o not in (rig, man) and o.type != "ARMATURE":
            bpy.data.objects.remove(o)
    height_m = max((man.matrix_world @ v.co).z for v in man.data.vertices)
    # Export in centimetres with no scale on the armature: a metre scene gives the FBX armature node a x100 scale,
    # which Unreal keeps in the skeleton's root and the IK retargeter then drops (2 cm soldiers).
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    man.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.scale = (100.0, 100.0, 100.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    path = out / f"soldier_{fid}_{variant}.fbx"
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, add_leaf_bones=False, bake_anim=False,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", use_mesh_modifiers=False,
                             colors_type="SRGB", mesh_smooth_type="FACE", primary_bone_axis="Y",
                             secondary_bone_axis="X")
    rec.update({"fbx": path.name, "tris": tri_count(man), "bones": len(rig.data.bones), "skin": race,
                "height_m": round(height_m, 3)})
    print(f"[soldier] {path.name}: {rec['tris']} tris, {rec['bones']} bones", flush=True)
    return rec


def main() -> None:
    a = args()
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    camo_dir = pathlib.Path(a.camo).resolve()
    factions = {f["id"]: f for f in json.loads((REPO / "data" / "factions.json").read_text("utf-8"))["factions"]}
    records = []
    for fid in [f for f in a.factions.split(",") if f]:
        if fid not in kit.KIT or fid not in factions:
            raise SystemExit(f"unknown faction {fid}")
        if not (camo_dir / f"{fid}_camo.png").exists():
            raise SystemExit(f"missing {camo_dir / f'{fid}_camo.png'}: run tools/art/camo.py first")
        for v in range(a.variants):
            records.append(build(fid, factions[fid], camo_dir, a.seed, v, out))
    (out / "soldiers_game.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
