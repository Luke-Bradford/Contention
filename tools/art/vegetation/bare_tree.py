"""Leafless deciduous trees for winter/late-autumn maps, grown from a seed (self-built, ADR-0010 addendum).

Run inside Blender 5.x to export variants:
    blender -b -P tools/art/vegetation/bare_tree.py -- --out build/art/trees [--count 4] [--seed 1] [--preview]

Or import and call `tree(name, seed, height)` from another Blender script (street_scene.py does).

A tree is a trunk that recursively forks: each branch is a polyline that wanders, droops with its own weight
and tapers; children sprout along it at an angle, shorter and thinner, down to twigs a centimetre thick.
Branches are tapered curves converted to one mesh. Same seed, same tree.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

import bpy
from mathutils import Matrix, Vector

SEGMENTS = 9          # points per branch
MIN_RADIUS = 0.006    # stop forking below this (twig) radius


def bark_material(name: str = "bark"):
    """Wet, dark grey-brown bark with vertical furrows."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (14.0, 14.0, 2.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    furrow = nt.nodes.new("ShaderNodeTexNoise"); furrow.inputs["Scale"].default_value = 3.0
    furrow.inputs["Detail"].default_value = 8.0
    nt.links.new(mp.outputs[0], furrow.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.025, 0.022, 0.02, 1)
    ramp.color_ramp.elements[1].color = (0.11, 0.10, 0.09, 1)
    nt.links.new(furrow.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.6
    nt.links.new(furrow.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _perpendicular(d: Vector) -> Vector:
    p = d.cross(Vector((0, 0, 1)))
    return (p if p.length > 1e-4 else d.cross(Vector((1, 0, 0)))).normalized()


def grow(rng: random.Random, height: float):
    """Returns branches as lists of (point, radius)."""
    out: list[list[tuple[Vector, float]]] = []

    def branch(start: Vector, d: Vector, length: float, radius: float, depth: int):
        pts = [(start.copy(), radius)]
        p, step = start.copy(), length / (SEGMENTS - 1)
        for i in range(1, SEGMENTS):
            # wander, droop a little with length, lean back up towards the light at the tips
            d = (d + Vector((rng.gauss(0, 0.18), rng.gauss(0, 0.18), rng.gauss(0, 0.1)))
                 + Vector((0, 0, -0.04 * depth_droop(depth)))).normalized()
            d = (d + Vector((0, 0, 0.06))).normalized()
            p = p + d * step
            pts.append((p.copy(), radius * (1 - 0.85 * i / (SEGMENTS - 1))))
        out.append(pts)
        if depth == 0 or radius < MIN_RADIUS:
            return
        for i in range(2 if depth > 1 else 1, SEGMENTS):
            if rng.random() > (0.8 if depth > 1 else 0.9):
                continue
            pos, r = pts[i]
            tangent = (pts[min(i + 1, SEGMENTS - 1)][0] - pts[i - 1][0]).normalized()
            spin = Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, tangent)
            out_dir = spin @ _perpendicular(tangent)
            angle = math.radians(rng.uniform(28, 55))
            cd = (tangent * math.cos(angle) + out_dir * math.sin(angle)).normalized()
            frac = 1 - i / SEGMENTS
            branch(pos, cd, length * rng.uniform(0.5, 0.75) * (0.5 + 0.7 * frac), r * rng.uniform(0.55, 0.8),
                   depth - 1)

    def depth_droop(depth: int) -> float:
        return 1.0 / (depth + 1)

    trunk_r = 0.035 * height ** 0.9
    branch(Vector((0, 0, 0)), Vector((rng.gauss(0, 0.05), rng.gauss(0, 0.05), 1)).normalized(), height * 0.55,
           trunk_r, 5)
    return out


def tree(name: str, seed: int, height: float = 9.0):
    """Build one tree as a mesh object at the origin; returns it."""
    rng = random.Random(seed)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0       # point radius scales this
    cu.bevel_resolution = 1
    cu.use_fill_caps = True
    for pts in grow(rng, height):
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, (co, r) in zip(sp.points, pts):
            p.co = (*co, 1.0)
            p.radius = r
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(bark_material())
    # one mesh, so it can be instanced cheaply and exported
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    out = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(out)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for i in range(a.count):
        t = tree(f"bare_tree_{i}", a.seed * 1000 + i, height=7.0 + 2.0 * (i % 3))
        t.location.x = i * 8.0
        print(f"[tree] {t.name}: {len(t.data.polygons)} faces", flush=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=str(out / "bare_trees.fbx"), use_selection=True)
    if a.preview:
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 32
        w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.6, 0.62, 0.65, 1)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
        cam.location = (a.count * 4 - 4, -30, 5)
        cam.rotation_euler = (Vector((a.count * 4 - 4, 0, 5)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = 1600, 800
        sc.render.filepath = str(out / "bare_trees.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
