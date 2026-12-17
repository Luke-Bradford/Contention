"""Render the changing load bed and reflected light with the original Vale poses."""

import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_take_stage import build, deps, record, depth_pass
from junction_stage import LOADER
from shear_stage import install
from aftermath_scene import kit, shot
from aftermath_surface import scratch
from cooling_clock import BOWS, TIMES, STEPS, REGIONS, cloth, ease, heat
from junction_clock import COUNT


def finish(name, colour, metal=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Roughness"].default_value = 0.73
    p.inputs["Metallic"].default_value = metal
    return mat


def supports(sc):
    steel = finish("Blistered tubing", (0.138, 0.113, 0.089), 0.44)
    profile = [
        (-1.144, 2.04),
        (-1.068, 2.96),
        (-0.954, 3.117),
        (-0.72, 3.193),
        (0, 3.219),
        (0.72, 3.193),
        (0.954, 3.117),
        (1.068, 2.96),
        (1.144, 2.04),
    ]
    data = bpy.data.curves.new("Bare hoops", "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = 0.036
    data.bevel_resolution = 1
    for i, x in enumerate(BOWS):
        spline = data.splines.new("POLY")
        spline.points.add(len(profile) - 1)
        for j, (y, z) in enumerate(profile):
            spline.points[j].co = (
                x + 0.04 * np.cos(3 * i + j),
                y,
                z - 0.012 * np.sin(i + j),
                1.0,
            )
    obj = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(obj)
    data.materials.append(steel)
    obj.matrix_world = LOADER

    def buckle(step):
        for i, (spline, x) in enumerate(zip(data.splines, BOWS, strict=True)):
            drop = (
                ease(step, 18 - 3 * i, 22 - 3 * i) * (0.08, 0.44, 0.26, 0.08, 0.73)[i]
            )
            for j, (y, z) in enumerate(profile):
                k = (z - 2.04) * drop
                spline.points[j].co = (
                    x + 0.04 * np.cos(3 * i + j) - k * 0.63,
                    y + k * 0.14,
                    z - 0.012 * np.sin(i + j) - k * (0.83 - 0.22 * y),
                    1.0,
                )

    return buckle


def scorching(sc):
    # Continue the registered cab shader across the actual load bed.
    ramps = []
    for name in ("Break crushed", "Cargo cover", "Axle 3"):
        for mat in sc.objects[name].data.materials:
            if not mat or not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if (
                    node.type == "MAP_RANGE"
                    and abs(
                        node.inputs[1].default_value
                        - node.inputs[2].default_value
                        - 0.94
                    )
                    < 0.0001
                ):
                    ramps.append((node, node.inputs[1].default_value))
    if not ramps:
        raise ValueError("Absent cab char")

    def apply(step):
        for node, start in ramps:
            radius = start + (7.05 - start) * ease(step, -1, 20)
            node.inputs[1].default_value = radius
            node.inputs[2].default_value = radius - 1.46

    return apply


def cover(sc):
    ob = sc.objects["Cargo cover"]
    src = ob.data
    local = LOADER.inverted() @ ob.matrix_world
    inv = local.inverted()
    xyz = np.array([(local @ v.co)[:] for v in src.vertices])
    if len(xyz) != 4705 or not src.materials[3].name.startswith(
        "Hauler | Tensioned canvas"
    ):
        raise ValueError("Unexpected cover")
    for name, tone in [
        ("Singe", (0.076, 0.04, 0.019)),
        ("Char", (0.011, 0.009, 0.007)),
        ("Ash", (0.152, 0.123, 0.095)),
    ]:
        src.materials.append(finish(name, tone))
    used = len(src.materials) - 3

    def change(step):
        points, d = cloth(xyz, step)
        mesh = bmesh.new()
        mesh.from_mesh(src)
        removed = []
        for f in mesh.faces:
            if f.material_index != 3:
                continue
            key = [v.index for v in f.verts]
            distance = d[key].mean()
            if distance < 0:
                removed.append(f)
                continue
            if step and distance < 1.12:
                f.material_index = (
                    used
                    + int(distance < 0.76)
                    + int(distance < 0.12 and key[0] % 4 == 0)
                )
            for v in f.verts:
                v.co = inv @ Vector(points[v.index])
        bmesh.ops.delete(mesh, geom=removed, context="FACES")
        dst = bpy.data.meshes.new("Remaining fabric")
        mesh.to_mesh(dst)
        mesh.free()
        old = ob.data
        for m in src.materials:
            dst.materials.append(m)
        ob.data = dst
        if old != src and old.users == 0:
            bpy.data.meshes.remove(old)
        return len(dst.polygons)

    return change


def lamps(sc):
    bulbs = [o.data for o in sc.objects if o.name.startswith("Cab glow")]
    if len(bulbs) != 3:
        raise ValueError("Missing cab lamps")
    back = bulbs[1].copy()
    ob = bpy.data.objects.new("Light inside exposed bed", back)
    sc.collection.objects.link(ob)

    def set_light(step):
        cab, spill, cloth = heat(TIMES[step])
        ob.location = LOADER @ Vector((0.54 - 3.38 * ease(step, 0, 18), -0.52, 2.86))
        for b, w in zip(bulbs, (530 * cab, 410 * cab, 119 * spill), strict=True):
            b.energy = w
        back.energy = 736 * cloth

    return set_light


def render(court, out, h, steps, *, replacement=None):

    if not steps or h not in REGIONS or not set(steps) <= set(STEPS):
        raise ValueError("Invalid stages")
    out.mkdir()
    sc, pose = build(court, h, 9)
    bend = install(sc, pose, out)
    select = kit(sc, court, h)
    marks = scratch(sc)
    f = COUNT - 1
    pose(f, True)
    select(f, "aftermath")
    marks("aftermath", f)
    bend(f)
    files = depth_pass(sc, out)
    rec = record(sc, h)
    rec["loader"] = [list(row) for row in LOADER]
    (out / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")
    x, y, w, height = REGIONS[h]
    r = sc.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
    r.border_min_y, r.border_max_y = (
        (720 - y - height + 0.25) / 720,
        (720 - y + 0.25) / 720,
    )
    buckle = supports(sc)
    char = scorching(sc)
    light = lamps(sc)
    change = cover(sc)
    stats = {}
    for step in steps:
        char(step)
        buckle(step)
        light(step)
        stats[step] = change(step)
        if replacement is not None:
            replacement(sc, step)
        sc.view_layers[0].update()
        print("COOL", step, stats[step], flush=True)
        shot(sc, files, out, f"{step:02}")
    (out / "counts.json").write_text(json.dumps(stats), encoding="utf8")


if __name__ == "__main__":
    court, v, s, b, out, h, *steps = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(b).resolve(strict=True)))
    deps(Path(v).resolve(strict=True), Path(s).resolve(strict=True))
    render(
        Path(court).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        list(map(int, steps)) or STEPS,
    )
