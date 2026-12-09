"""Meshes for the look-dev street's debris (#557), built in Blender by script and exported as one FBX per mesh for
tools/unreal/street_debris.py to import (CLAUDE.md rule 5: assets made by script, never committed). Self-made: no scan,
no marketplace asset (ADR-0009, ADR-0012).

Run with Blender 5.x (headless, seconds):
    blender -b -P tools/unreal/street_debris_meshes.py -- --out Saved/Debris

Each mesh stands on its origin (z = 0 is the ground), +Z up, metres. Material slots: "concrete" and "brick" (the
slot names street_debris.py binds its materials to). Same seed, same meshes.
    debris_chunk_0..2   a broken lump of concrete, 10 to 35 cm: a cube cut by random planes, so its faces are flat
    debris_brick_0..1   a brick and a half brick, about 22 x 10 x 6 cm
    debris_slab_0..1    a thin slab fragment, 45 to 80 cm across, 6 to 9 cm thick, one edge ragged
    debris_pile_0..2    a heap of 14 to 22 pieces of the above, 70 to 110 cm across, as a fallen facade leaves at its foot
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def material(name, rgb):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    return m


def lump(rng, size, flat=1.0, cuts=5):
    """A convex lump: a box (x, y, z extents size * (1, rng, flat)) cut by `cuts` random planes."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size, v.co.y * size * rng.uniform(0.6, 1.1), v.co.z * size * flat))
    for _ in range(cuts):
        normal = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
        offset = size * rng.uniform(0.25, 0.42)
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=0.0001, plane_co=normal * offset, plane_no=normal,
                               clear_outer=True, use_snap_center=False)
        # Cap the cut.
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def brick(rng, half=False):
    length = 0.22 * (0.5 if half else 1.0) * rng.uniform(0.9, 1.0)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * length, v.co.y * 0.105, v.co.z * 0.065))
        if half and v.co.x > 0:   # a broken end: skewed
            v.co.y += rng.uniform(-0.01, 0.01)
            v.co.z += rng.uniform(-0.012, 0.0)
    return bm


def slab(rng):
    w, d = rng.uniform(0.45, 0.8), rng.uniform(0.35, 0.6)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    th = rng.uniform(0.06, 0.09)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * th))
        if v.co.x > 0 and v.co.y > 0:   # one ragged corner: pulled in, cut diagonally
            v.co.x -= rng.uniform(0.05, 0.2)
            v.co.y -= rng.uniform(0.04, 0.15)
    return bm


def place(bm_dest, bm_src, loc, euler, slot):
    """Copy bm_src into bm_dest at loc, rotated by euler, every face on material slot `slot`."""
    m = Matrix.Translation(loc) @ Euler(euler).to_matrix().to_4x4()
    mapping = {}
    for v in bm_src.verts:
        mapping[v] = bm_dest.verts.new(m @ v.co)
    for f in bm_src.faces:
        try:
            nf = bm_dest.faces.new([mapping[v] for v in f.verts])
            nf.material_index = slot
        except ValueError:
            pass   # a face that already exists (two lumps sharing a plane): skip


def to_object(name, bm, slots):
    # Sit on the ground: the lowest vertex at z = 0, the centre of the footprint on the origin.
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    bmesh.ops.translate(bm, vec=Vector((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    for s in slots:
        mesh.materials.append(s)
    return ob


def pile(rng, concrete, brick_m):
    """A heap: pieces dropped within a radius, taller toward the middle, tumbled."""
    dest = bmesh.new()
    radius = rng.uniform(0.35, 0.55)
    for _ in range(rng.randint(14, 22)):
        a, r = rng.uniform(0, math.tau), radius * math.sqrt(rng.random())
        height = (1.0 - (r / radius) ** 2) * 0.22
        kind = rng.random()
        if kind < 0.45:
            src, slot = brick(rng, rng.random() < 0.4), 1
        elif kind < 0.8:
            src, slot = lump(rng, rng.uniform(0.1, 0.26)), 0
        else:
            src, slot = slab(rng), 0
            for v in src.verts:
                v.co *= 0.6
        place(dest, src, Vector((r * math.cos(a), r * math.sin(a), height * rng.uniform(0.4, 1.0) + 0.05)),
              (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, math.tau)), slot)
        src.free()
    return dest


def export(ob, out):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(out / f"{ob.name}.fbx"), use_selection=True, apply_unit_scale=True,
                             bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)
    print(f"[debris] {ob.name}: {len(ob.data.polygons)} faces, {ob.dimensions.x:.2f} x {ob.dimensions.y:.2f} x "
          f"{ob.dimensions.z:.2f} m", flush=True)
    bpy.data.objects.remove(ob)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    concrete, brick_m = material("concrete", (0.45, 0.45, 0.43)), material("brick", (0.45, 0.2, 0.14))
    slots = [concrete, brick_m]
    rng = random.Random(557)
    for i in range(3):
        bm = lump(rng, rng.uniform(0.12, 0.34), flat=rng.uniform(0.5, 0.9))
        for f in bm.faces:
            f.material_index = 0
        export(to_object(f"debris_chunk_{i}", bm, slots), out)
    for i in range(2):
        bm = brick(rng, half=i == 1)
        for f in bm.faces:
            f.material_index = 1
        export(to_object(f"debris_brick_{i}", bm, slots), out)
    for i in range(2):
        bm = slab(rng)
        for f in bm.faces:
            f.material_index = 0
        export(to_object(f"debris_slab_{i}", bm, slots), out)
    for i in range(3):
        export(to_object(f"debris_pile_{i}", pile(rng, concrete, brick_m), slots), out)


main()
