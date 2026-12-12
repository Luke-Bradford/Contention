"""Split the army vehicles of Codex run 13 into the hull and turret meshes the battle view draws (#628).

Run with Blender 5.x (headless, CPU only, a few minutes):
    blender -b --factory-startup -P tools/unreal/vehicle_split.py -- --handover D:/Contention/work/assets-r13-army --out D:/Contention/work/628/army

Reads manifest.json of the hand-over and, for every unit, state and LOD, imports the GLB and writes (vehicle_states.py has
the rule and the names):
  <unit>_<state>_hull_lod<n>.fbx     every mesh except turret and weapon, joined; origin = the unit's origin
  <unit>_<state>_turret_lod<n>.fbx   turret + weapon, joined; origin on the turret ring so the game can turn it in place
                                     (intact and damaged only: a wreck's turret lies where it was thrown and stays in the hull)
  vehicles.json                      per unit: faction, family, ring_m, and per state the triangle counts and material names
The GLBs' materials are kept by name and stripped of their nodes (the textures are imported by setup_vehicles_r13.py from the
hand-over's textures/ folder, with the sidecar maps the manifest lists), so no embedded texture is imported twice. The ground
residue (a scorch quad under a wreck) stays in the hull mesh as its own material slot. Nothing is written until every GLB
has been read and split; the wheels and the weapon carry their axle and radius per vertex in UV1 and UV2 (#634), so the
material can turn them without splitting the mesh; each FBX is written to a temp name and renamed.
"""
import argparse
import json
import os
import pathlib
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vehicle_states  # noqa: E402  (this folder)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--handover", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--units", default="", help="comma list of unit ids (default: every unit in the manifest)")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for item in list(block):
            block.remove(item)


def strip_materials():
    """Keep each material's name, drop its nodes and textures: Unreal gets its own material per slot."""
    for mat in bpy.data.materials:
        mat.use_nodes = False
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)


def join(objects, name):
    """One mesh object from `objects` (mesh objects only), baked into world space; None if there are none."""
    meshes = [o for o in objects if o.type == "MESH" and len(o.data.polygons) > 0]
    if not meshes:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = world   # clearing the parent must not move the part
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    joined.data.name = name
    return joined


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def export(ob, path):
    tmp = path.with_suffix(".tmp.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(tmp), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             colors_type="SRGB", mesh_smooth_type="OFF", bake_anim=False)
    return tmp


def bbox_world(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def add_motion_uvs(ob, moves, origin_shift):
    """UV1 "Pivot" = (x, z) of the axle or trunnion in metres and UV2 "Anim" = (spin, 0) on every vertex (vehicle_states.py has
    the rule, setup_vehicles_r13.py's material the use): spin is a wheel's radius in metres, SPIN_GUN for the weapon, SPIN_NONE
    for the rest. The pivot is the node's origin (the hand-over puts a wheel's origin on its axle and the weapon's on its
    trunnion) minus origin_shift, the offset of the mesh's own origin from the world's (the turret ring for a turret). Every mesh
    gets both layers, so the joined mesh has the same three UV sets whatever parts it holds."""
    kind = vehicle_states.motion_kind(ob.name) if moves else None
    if ob.data.users > 1:
        ob.data = ob.data.copy()
    me = ob.data
    px, pz, spin = 0.0, 0.0, vehicle_states.SPIN_NONE
    if kind:
        org = ob.matrix_world.translation - origin_shift
        px, pz = org.x, org.z
        if kind == "gun":
            spin = vehicle_states.SPIN_GUN
        else:
            lo, hi = bbox_world(ob)
            spin = max(hi.x - lo.x, hi.z - lo.z) / 2.0
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[len(me.uv_layers) - 1])
    me.uv_layers[0].name = "UVMap"
    for name, value in (("Pivot", (px, pz)), ("Anim", (spin, 0.0))):
        layer = me.uv_layers.new(name=name)
        layer.data.foreach_set("uv", list(value) * len(me.loops))


def split_one(job, handover):
    """(hull object, turret object or None) for one GLB, in the scene; the objects keep their world-space geometry."""
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(handover / job["source"]))
    strip_materials()
    # glTF importing parents the parts under the unit's root empty and posed nodes carry their pose in their matrix: the
    # world matrices (kept by join()) are the model as the hand-over draws it.
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    names = {o.name: o for o in meshes}
    hull_names, turret_names = vehicle_states.split_names(list(names))
    if not job["turret"]:
        hull_names, turret_names = hull_names + turret_names, []   # a wreck: the thrown turret is part of the hull mesh
    ring = Vector(job["ring_m"])
    for n in hull_names:
        add_motion_uvs(names[n], job["turret"], Vector((0.0, 0.0, 0.0)))
    for n in turret_names:
        add_motion_uvs(names[n], job["turret"], ring)
    turret = join([names[n] for n in turret_names], "turret") if turret_names else None
    if turret is not None:
        # Ring-local: the vertices measured from the ring, so the mesh's origin is the ring.
        turret.data.transform(Matrix.Translation(-ring))
        turret.data.update()
    hull = join([names[n] for n in hull_names], "hull")
    if hull is None:
        raise SystemExit(f"{job['unit']} {job['state']} lod {job['lod']}: no hull mesh in {job['source']}")
    return hull, turret


def main():
    a = args()
    handover = pathlib.Path(a.handover).resolve()
    out = pathlib.Path(a.out).resolve()
    with open(handover / "manifest.json", encoding="utf-8") as f:
        manifest = json.load(f)
    wanted = {u for u in a.units.split(",") if u}
    jobs = [j for j in vehicle_states.jobs(manifest) if not wanted or j["unit"] in wanted]
    if not jobs:
        raise SystemExit("no jobs: --units names no unit of the manifest")
    written = []   # (temp path, final path)
    record = {}
    for job in jobs:
        hull, turret = split_one(job, handover)
        unit = record.setdefault(job["unit"], {"faction": job["faction"], "family": job["family"], "ring_m": job["ring_m"],
                                               "states": {}})
        state = unit["states"].setdefault(job["state"], {"lods": {}})
        state["lods"][job["lod"]] = {"hull_tris": triangles(hull), "turret_tris": triangles(turret) if turret else 0,
                                     "materials": [m.name for m in hull.data.materials]}
        for part, ob in (("hull", hull), ("turret", turret)):
            if ob is not None:
                final = out / vehicle_states.file_name(job["unit"], job["state"], part, job["lod"])
                out.mkdir(parents=True, exist_ok=True)
                written.append((export(ob, final), final))
        print(f"split {job['unit']} {job['state']} lod {job['lod']}: hull {triangles(hull)}"
              f" turret {triangles(turret) if turret else '-'}", flush=True)
    for tmp, final in written:
        os.replace(tmp, final)
    with open(out / "vehicles.json", "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
    print(f"wrote {len(written)} FBX files and vehicles.json to {out}")


main()
