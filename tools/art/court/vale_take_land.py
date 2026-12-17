"""Physical verge, stems and restrained surface contrast in the staging scene."""

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np
from math import cos, sin, tau
from random import Random
from vale_take_bank import positions, faces, bank


def finish(sc):
    # Retain the original parcel boundaries, damp patches, scans and normals.
    # The two contrasts in the earlier lawn amplified the same spots.
    turf = sc.objects["Land 360 512"].data.materials[0]
    nodes = turf.node_tree.nodes
    overlay = nodes["Mix (Legacy).008"]
    if overlay.blend_type != "OVERLAY":
        raise ValueError("Lawn composition changed")
    overlay.inputs[0].default_value = 0.31
    for ramp in nodes:
        if ramp.type == "VALTORGB" and ramp.name != "Color Ramp":
            a, b = ramp.color_ramp.elements
            a.color = tuple(0.73 * u + 0.27 * v for u, v in zip(a.color, b.color))
            b.color = tuple(0.64 * v + 0.36 * u for u, v in zip(a.color, b.color))
    wall = sc.objects["Churchyard and gardens"]
    slot = wall.material_slots["Brick"]
    mat = slot.material.copy()
    slot.material = mat
    t = mat.node_tree
    bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    pos = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.96
    noise.inputs["Detail"].default_value = 5
    t.links.new(pos, noise.inputs["Vector"])
    ramp = t.nodes.new("ShaderNodeValToRGB")
    a, b = ramp.color_ramp.elements
    a.position, b.position = 0.25, 0.76
    a.color = (0.069, 0.049, 0.032, 1)
    b.color = (0.27, 0.127, 0.073, 1)
    t.links.new(noise.outputs[0], ramp.inputs[0])
    t.links.new(ramp.outputs[0], bs.inputs["Base Color"])
    # Restrict the darker coping to the enclosure south of the house.
    # The same rose material is used elsewhere on the map.
    clip = len(wall.data.materials)
    coping = mat.copy()
    ramp = (
        next(n for n in coping.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        .inputs["Base Color"]
        .links[0]
        .from_node
    )
    a, b = ramp.color_ramp.elements
    a.color = (0.043, 0.038, 0.027, 1)
    b.color = (0.216, 0.113, 0.066, 1)
    ix = wall.data.materials.find("Rose")
    if ix < 0:
        raise ValueError("Coping slot")
    wall.data.materials.append(coping)
    for p in wall.data.polygons:
        if p.material_index != ix:
            continue
        x, y, z = p.center
        if 446 < x < 502 and 504 < y < 556 and z < 14:
            p.material_index = clip
    return turf


def profile(sc):
    turf = finish(sc)
    deps = bpy.context.evaluated_depsgraph_get()
    down = Vector((0, 0, -1))

    def read(ob):
        tree = BVHTree.FromObject(ob, deps)
        world = ob.matrix_world.copy()
        inv = world.inverted()

        def hit(x, y):
            p, _, idx, _ = tree.ray_cast(inv @ Vector((x, y, 13)), down, 6)
            return (
                ((world @ p).z, ob.data.polygons[idx].material_index)
                if p is not None
                else (0, -1)
            )

        return hit

    a, b, r = map(
        lambda name: read(sc.objects[name]),
        ("Land 360 512", "Land 512 512", "SM_ValeStreet"),
    )
    x, y = positions()
    ground, road, walk = (np.zeros_like(x) for _ in range(3))
    for idx in np.ndindex(x.shape):
        xy = x[idx], y[idx]
        ground[idx] = max(a(*xy)[0], b(*xy)[0])
        road[idx], k = r(*xy)
        walk[idx] = k in (2, 3)
    if not walk.any() or ground.min() <= 0:
        raise ValueError("No walk or ground")
    z = bank(ground, road, walk)
    mesh = bpy.data.meshes.new("Kerb bank")
    xyz = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    mesh.from_pydata(xyz.tolist(), [], faces().tolist())
    mesh.materials.append(turf)
    mesh.update()
    sc.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))
    # Matted stems and the occasional seed stalk at the change of grade.
    rng = Random(9141)
    vertices, triangles, slots = [], [], []
    for idx in zip(*np.nonzero((z > ground + 0.018) & (road == 0)), strict=True):
        px, py, pz = x[idx], y[idx], z[idx]
        patch = (
            0.46
            + 0.21 * sin(0.67 * py)
            + 0.17 * sin(py * 2.42 + px)
            + 0.12 * sin(5 * py)
        )
        if rng.random() > patch:
            continue
        height = rng.uniform(0.07, 0.23) * (0.66 + patch)
        for _ in range(7):
            angle = rng.uniform(0, tau)
            u, v = cos(angle), sin(angle)
            xx, yy = px + rng.uniform(-0.09, 0.09), py + rng.uniform(-0.09, 0.09)
            width = rng.uniform(0.011, 0.027)
            h = height * rng.uniform(0.67, 1.17)
            base = pz - 0.064
            triangles.append(tuple(range(len(vertices), len(vertices) + 3)))
            vertices.extend(
                [
                    (xx - width * v, yy + width * u, base),
                    (xx + width * v, yy - width * u, base),
                    (xx + u * h * 0.36 + 0.041, yy + v * h * 0.39, pz + h),
                ]
            )
            slots.append(rng.randrange(4))
    for _ in range(540):
        xx = rng.uniform(466, 498)
        py = 554.84 + rng.uniform(-0.83, 0.63)
        high = 0.94 + 0.21 * cos(2.1 * xx)
        if sin(xx * 0.89) + sin(xx * 1.84 + py * 0.45) < 0.5:
            continue
        grade = a(xx, py)[0]
        if not grade:
            continue
        for _ in range(32):
            angle = rng.uniform(0, tau)
            u, v = cos(angle), sin(angle)
            x0 = xx + rng.uniform(-0.37, 0.37)
            y0 = py + rng.uniform(-0.18, 0.18)
            top = grade + rng.uniform(0.32, 1.62) * high
            for n in range(4):
                z0 = top - 0.125 * n
                w = rng.uniform(0.036, 0.12)
                triangles.append(tuple(range(len(vertices), len(vertices) + 3)))
                vertices.extend(
                    [
                        (x0 - w * v, y0 + w * u, z0 - 0.1),
                        (x0 + w * v, y0 - w * u, z0 - 0.1),
                        (x0 + w * 1.6 * u, y0 + w * 1.6 * v, z0 + 0.085),
                    ]
                )
                slots.append(1 if rng.random() < 0.72 else 2)
            triangles.append(tuple(range(len(vertices), len(vertices) + 3)))
            vertices.extend(
                [
                    (x0 - 0.025, y0, grade - 0.07),
                    (x0 + 0.025, y0 + 0.031, grade - 0.07),
                    (x0, y0, top),
                ]
            )
            slots.append(1)
    mesh = bpy.data.meshes.new("Uncut margin")
    mesh.from_pydata(vertices, [], triangles)
    for mat in list(sc.objects["Autumn verge"].data.materials)[:4]:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", slots)
    mesh.update()
    sc.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))
    print("Bank samples, stems", int((z > ground).sum()), len(slots), flush=True)
