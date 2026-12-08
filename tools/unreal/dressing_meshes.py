"""Meshes for map dressing (#222), built in Blender by script and exported as one FBX per mesh for
tools/unreal/setup_dressing.py to import (CLAUDE.md rule 5: assets made by script, never committed).

Run with Blender 5.x (headless, ~1-2 min):
    blender -b -P tools/unreal/dressing_meshes.py -- --out Saved/Dressing [--cc0 D:/Tools/cc0]

Everything is self-made (ADR-0010 addendum) except the Poly Haven props (CC0, from <cc0>/polyhaven/models, fetched by
tools/assets/fetch_polyhaven.py). Same seed, same meshes. Each mesh stands on its origin (z = 0 is the ground), +Z up,
metres. Material slot names are what setup_dressing.py binds its materials to:
    bark, bark_birch, bark_pine, needles, leaves_dry, hedge, stone, and the Poly Haven models' own.

Meshes (docs/design/map01-dressing.md, data/maps/greybox_01/dressing.json -> assets):
    tree_birch_0..2, tree_oak_0..1, tree_hornbeam_0..1, tree_lime_0..1, tree_fruit_0..1, tree_willow_0, tree_alder_0
        bare deciduous trees from tools/art/vegetation/bare_tree.py; oaks keep clumps of dry brown leaves
    tree_pine_0..2    Scots pine: tall bare trunk, orange upper bark, an irregular flat-topped crown of needle masses
    snag_0..1         dead standing trunk, broken top, a few stubs
    shrub_0..2        multi-stemmed bare hazel/elder clumps, ~2 m (scaled per band in the game)
    hedge_0..3        one 2 m hedge cell: a dense, lumpy twig-and-ivy mass, 2 m wide, ~2 m tall, with twigs poking out
    gravestone_0..1   upright slab on a plinth, ~1 m
    pole_0            a timber power pole from the Poly Haven kit (one of its presets, joined)
    lamp_0, barrel_0, tyre_0, bin_0, utility_box_0   Poly Haven props, joined
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector, noise

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "art" / "vegetation"))
import bare_tree  # noqa: E402


def material(name: str, rgb=(0.3, 0.3, 0.3)):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    return m


def new_object(name: str, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def join(objects, name: str):
    """Joins mesh objects into one named object (transforms applied)."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    ob.name = name
    ob.data.name = name
    return ob


def set_material(ob, name: str):
    ob.data.materials.clear()
    ob.data.materials.append(material(name))


# ---- trees ------------------------------------------------------------------------------------------------------

def blob(bm, centre: Vector, radius: Vector, rng: random.Random, subdiv=2, rough=0.35, mat_index=0):
    """A lumpy, noise-displaced ellipsoid added to bm (crown masses, leaf clumps, hedge lumps)."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    seed = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for v in ret["verts"]:
        d = v.co.normalized()
        n = noise.fractal(d * 1.7 + seed, 0.5, 2.0, 3)
        v.co = centre + Vector((d.x * radius.x, d.y * radius.y, d.z * radius.z)) * (1.0 + rough * n)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat_index
        f.smooth = True
    return ret["verts"]


def cylinder(bm, a: Vector, b: Vector, ra: float, rb: float, sides=8, mat_index=0):
    """Tapered open cylinder from a (radius ra) to b (radius rb) with a cap at b."""
    axis = (b - a)
    rot = axis.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    ring_a, ring_b = [], []
    for i in range(sides):
        ang = 2 * math.pi * i / sides
        d = rot @ Vector((math.cos(ang), math.sin(ang), 0))
        ring_a.append(bm.verts.new(a + d * ra))
        ring_b.append(bm.verts.new(b + d * rb))
    for i in range(sides):
        j = (i + 1) % sides
        f = bm.faces.new((ring_a[i], ring_a[j], ring_b[j], ring_b[i]))
        f.material_index = mat_index
        f.smooth = True
    cap = bm.faces.new(ring_b)
    cap.material_index = mat_index


def deciduous(name: str, seed: int, height: float, bark: str = "bark", dry_leaves: float = 0.0):
    ob = bare_tree.tree(name, seed, height)
    set_material(ob, bark)
    if dry_leaves > 0:
        # Oaks hold dry brown leaves into winter: clumps near branch tips in the upper crown.
        rng = random.Random(seed * 7 + 3)
        bm = bmesh.new()
        verts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        high = [v for v in verts if v.z > height * 0.45]
        for _ in range(int(dry_leaves)):
            c = rng.choice(high)
            blob(bm, c, Vector((0.7, 0.7, 0.45)) * rng.uniform(0.6, 1.2), rng, subdiv=1, rough=0.5)
        me = bpy.data.meshes.new(name + "_leaves")
        bm.to_mesh(me)
        bm.free()
        lv = new_object(name + "_leaves", me)
        set_material(lv, "leaves_dry")
        ob = join([ob, lv], name)
    return ob


def pine(name: str, seed: int, height: float):
    """Scots pine: straight trunk (grey-brown low, orange high), branches in the top third, needle masses at their
    ends forming an irregular, flat-topped crown."""
    rng = random.Random(seed)
    bm = bmesh.new()
    lean = Vector((rng.gauss(0, 0.03), rng.gauss(0, 0.03), 1)).normalized()
    top = lean * height
    r0 = 0.012 * height + 0.06
    cylinder(bm, Vector((0, 0, -0.2)), lean * height * 0.55, r0, r0 * 0.6, 10, 0)
    cylinder(bm, lean * height * 0.55, top, r0 * 0.6, 0.03, 8, 1)
    crown_base = height * rng.uniform(0.58, 0.68)
    whorls = rng.randint(9, 13)
    for w in range(whorls):
        t = w / (whorls - 1)
        z = crown_base + (height * 0.97 - crown_base) * t
        reach = (1.0 - 0.55 * t) * rng.uniform(1.8, 2.8)  # wide, then flat-topped (little taper)
        for _ in range(rng.randint(2, 4)):
            ang = rng.uniform(0, 2 * math.pi)
            out = Vector((math.cos(ang), math.sin(ang), rng.uniform(0.05, 0.35))).normalized()
            start = lean * z
            end = start + out * reach
            cylinder(bm, start, end, 0.05 * (1 - t) + 0.02, 0.015, 5, 1)
            for k in range(rng.randint(1, 3)):
                c = start + out * reach * rng.uniform(0.55, 1.0) + Vector((0, 0, rng.uniform(0.0, 0.3)))
                blob(bm, c, Vector((1.0, 1.0, 0.5)) * rng.uniform(0.7, 1.15), rng, subdiv=2, rough=0.45,
                     mat_index=2)
    blob(bm, top - Vector((0, 0, 0.3)), Vector((1.1, 1.1, 0.6)), rng, subdiv=2, rough=0.4, mat_index=2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    for m in ("bark", "bark_pine", "needles"):
        me.materials.append(material(m))
    return ob


def snag(name: str, seed: int, height: float):
    rng = random.Random(seed)
    bm = bmesh.new()
    r0 = 0.03 * height + 0.05
    top = Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), height))
    cylinder(bm, Vector((0, 0, -0.2)), top, r0, r0 * 0.45, 9)
    for _ in range(rng.randint(3, 6)):
        z = rng.uniform(0.35, 0.9) * height
        ang = rng.uniform(0, 2 * math.pi)
        a = Vector((top.x * z / height, top.y * z / height, z))
        b = a + Vector((math.cos(ang), math.sin(ang), rng.uniform(0.2, 0.8))).normalized() * rng.uniform(0.4, 1.5)
        cylinder(bm, a, b, r0 * 0.3, 0.02, 5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material("bark"))
    return ob


def shrub(name: str, seed: int):
    rng = random.Random(seed)
    stems = []
    for i in range(rng.randint(3, 5)):
        t = bare_tree.tree(f"{name}_{i}", seed * 31 + i, rng.uniform(1.6, 2.4))
        t.location = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0)
        t.rotation_euler = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28))
        stems.append(t)
    ob = join(stems, name)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    set_material(ob, "bark")
    return ob


# ---- hedge ------------------------------------------------------------------------------------------------------

def hedge(name: str, seed: int):
    """One hedge cell: lumps filling a 2 x 2 m footprint to ~2 m (never under 1.8 m), with twigs poking out of the
    top and sides so the silhouette is not a smooth box. Laid along X; the game rotates and jitters it."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for _ in range(9):
        c = Vector((rng.uniform(-0.75, 0.75), rng.uniform(-0.35, 0.35), rng.uniform(0.6, 1.3)))
        blob(bm, c, Vector((rng.uniform(0.6, 0.85), rng.uniform(0.6, 0.75), rng.uniform(0.65, 0.85))), rng,
             subdiv=2, rough=0.3)
    # Twigs: thin spikes out of the mass (bare hawthorn/blackthorn tips).
    for _ in range(70):
        ang = rng.uniform(0, 2 * math.pi)
        a = Vector((rng.uniform(-0.9, 0.9), math.sin(ang) * 0.6, rng.uniform(1.2, 1.9)))
        d = Vector((rng.gauss(0, 0.4), math.sin(ang) * 0.8, rng.uniform(0.3, 1.0))).normalized()
        cylinder(bm, a, a + d * rng.uniform(0.25, 0.55), 0.015, 0.004, 4, 1)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material("hedge"))
    me.materials.append(material("bark"))
    return ob


def gravestone(name: str, seed: int):
    rng = random.Random(seed)
    bm = bmesh.new()
    w, t = rng.uniform(0.5, 0.7), 0.12
    h = rng.uniform(0.7, 1.0)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(Vector((0, 0, 0.1)), None, Vector((w + 0.3, 0.9, 0.2))))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(Vector((0, 0.3, 0.2 + h / 2)), None,
                                                                 Vector((w, t, h))))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material("stone"))
    return ob


# ---- Poly Haven props -------------------------------------------------------------------------------------------

def polyhaven(cc0: pathlib.Path, model: str, name: str, prefix: str | None = None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(cc0 / "polyhaven" / "models" / model / f"{model}.gltf"))
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if prefix:
        new = [o for o in new if o.name.startswith(prefix)]
    for o in bpy.data.objects:
        if o not in before and o not in new:
            o.select_set(False)
    ob = join(new, name)
    # Re-centre on its footprint, base at z = 0.
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    vs = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
    z0 = min(v.z for v in vs)
    ob.data.transform(Matrix.Translation((-cx, -cy, -z0)))
    for o in [o for o in bpy.data.objects if o not in before and o is not ob]:
        bpy.data.objects.remove(o)
    return ob


# ---- export -----------------------------------------------------------------------------------------------------

def export(ob, out: pathlib.Path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=str(out / f"{ob.name}.fbx"), use_selection=True, apply_unit_scale=True,
                             bake_space_transform=True, mesh_smooth_type="FACE", path_mode="COPY",
                             embed_textures=True, add_leaf_bones=False)
    print(f"[dressing] {ob.name}: {len(ob.data.polygons)} faces, height {ob.dimensions.z:.2f} m", flush=True)
    bpy.data.objects.remove(ob)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cc0", default="D:/Tools/cc0")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cc0 = pathlib.Path(a.cc0)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    for i in range(3):
        export(deciduous(f"tree_birch_{i}", 1100 + i, 12.0 + i, "bark_birch"), out)
    for i in range(2):
        export(deciduous(f"tree_oak_{i}", 1200 + i, 13.0 + i, "bark", dry_leaves=40), out)
        export(deciduous(f"tree_hornbeam_{i}", 1300 + i, 10.0 + i), out)
        export(deciduous(f"tree_lime_{i}", 1400 + i, 13.0 + i), out)
        export(deciduous(f"tree_fruit_{i}", 1500 + i, 5.0 + i), out)
    export(deciduous("tree_willow_0", 1600, 8.0), out)
    export(deciduous("tree_alder_0", 1700, 10.0), out)
    for i in range(3):
        export(pine(f"tree_pine_{i}", 1800 + i, 18.0 + 2 * i), out)
        export(shrub(f"shrub_{i}", 2000 + i), out)
    for i in range(2):
        export(snag(f"snag_{i}", 1900 + i, 7.0 + 2 * i), out)
        export(gravestone(f"gravestone_{i}", 2200 + i), out)
    for i in range(4):
        export(hedge(f"hedge_{i}", 2100 + i), out)

    export(polyhaven(cc0, "modular_electricity_poles", "pole_0", "preset_03_"), out)
    export(polyhaven(cc0, "street_lamp_01", "lamp_0"), out)
    export(polyhaven(cc0, "Barrel_01", "barrel_0"), out)
    export(polyhaven(cc0, "old_tyre", "tyre_0"), out)
    export(polyhaven(cc0, "metal_trash_can", "bin_0"), out)
    export(polyhaven(cc0, "utility_box_01", "utility_box_0"), out)
    print("[dressing] done", flush=True)


if __name__ == "__main__":
    main()
