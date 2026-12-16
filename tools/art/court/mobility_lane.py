"""A churned gateway for the carrier already crossing this patch in the wide shot."""

from math import sin, cos
from random import Random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def ruts(scene):
    land = scene.objects["Land 512 512"]
    tree = BVHTree.FromObject(land, bpy.context.evaluated_depsgraph_get())
    matrix = land.matrix_world.copy()
    inv = matrix.inverted()

    def point(x, y, z):
        hit = tree.ray_cast(inv @ Vector((x, y, 13)), Vector((0, 0, -1)), 6)[0]
        if hit is None:
            raise ValueError("Outside lane")
        return (x, y, (matrix @ hit).z + z)

    r = Random(106).uniform
    vertices, faces, slots = [], [], []

    def quad(a, b, c, d, index):
        n = len(vertices)
        vertices.extend((a, b, c, d))
        faces.append((n, n + 1, n + 2, n + 3))
        slots.append(index)

    # Fixed impressions from the approach, ending beneath the carrier.
    for side in (1, -1):
        prev = None
        for i in range(236):
            x = 512.25 + i * 0.066
            y = (
                581.07
                + 0.62 * min(1.0, (x - 512) / 6)
                + 0.13 * sin(0.66 * x)
                + side * 1.25
            )
            w = 0.366 + 0.072 * sin(3.8 * x) + 0.034 * cos(8.3 * x)
            row = [
                point(
                    x, y + off * w, r(0.009, 0.021) if abs(off) < 1 else r(0.019, 0.049)
                )
                for off in (-1.33, -0.77, 0.01, 0.74, 1.34)
            ]
            if prev:
                for j in range(4):
                    quad(
                        prev[j],
                        row[j],
                        row[j + 1],
                        prev[j + 1],
                        (2 if j in (0, 3) else 0) + int(r(0, 1.99)),
                    )
            if i % 3 == 0 and r(0, 1) > 0.22:
                quad(
                    point(x - 0.08, y - w * 0.81, 0.023),
                    point(x - 0.02, y - w * 0.81, 0.024),
                    point(x + 0.08, y + w * 0.73, 0.021),
                    point(x + 0.02, y + w * 0.61, 0.028),
                    4,
                )
            if sin(0.047 * i + 0.31 * side) < -0.64 and i > 28:
                width = w * (0.63 + 0.13 * sin(1.36 * i) + r(-0.094, 0.08))
                quad(
                    point(x - 0.044, y - width, 0.025),
                    point(x + 0.044, y - width, 0.025),
                    point(x + 0.044, y + width, 0.025),
                    point(x - 0.044, y + width, 0.025),
                    5,
                )
            for _ in range(6):
                dx = r(0.01, 0.084)
                dy = r(0.02, 0.075)
                cy = y + w * (1 if r(0, 1) < 0.5 else -1) * r(0.88, 2.42)
                quad(
                    point(x - dx, cy - dy, 0.002),
                    point(x + dx, cy - dy, 0.012),
                    point(x + 0.33 * dx, cy + dy, r(0.015, 0.07)),
                    point(x - 0.44 * dx, cy + 0.77 * dy, 0.02),
                    int(r(1.1, 4.7)),
                )
            prev = row
    data = bpy.data.meshes.new("Compressed earth")
    data.from_pydata(vertices, [], faces)
    for i, rgb in enumerate(
        (
            (0.057, 0.042, 0.027),
            (0.069, 0.05, 0.035),
            (0.078, 0.063, 0.037),
            (0.071, 0.048, 0.027),
            (0.036, 0.028, 0.021),
            (0.062, 0.057, 0.049),
        )
    ):
        mat = bpy.data.materials.new("Rutted earth")
        mat.use_nodes = True
        node = mat.node_tree.nodes["Principled BSDF"]
        node.inputs["Base Color"].default_value = (*rgb, 1)
        node.inputs["Roughness"].default_value = 0.235 if i == 5 else 0.86
        data.materials.append(mat)
    data.polygons.foreach_set("material_index", slots)
    data.update()
    scene.collection.objects.link(bpy.data.objects.new(data.name, data))
