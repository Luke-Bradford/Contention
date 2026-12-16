"""Late autumn dressing for this staging junction. All coordinates in Vale metres."""

from math import sin, cos, pi
from random import Random
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def surface(mat, colour, grain, damp):
    # Keep the painted detail. Use world position so adjoining bits of road
    # share the same changes in aggregate, damp, and wind-blown dirt.
    g = mat.node_tree
    n = g.nodes.new
    wire = g.links.new
    bsdf = next(k for k in g.nodes if k.type == "BSDF_PRINCIPLED")
    target = bsdf.inputs["Base Color"]
    base = target.links[0].from_socket
    pos = n("ShaderNodeNewGeometry").outputs["Position"]

    def noise(scale, detail):
        tex = n("ShaderNodeTexNoise")
        wire(pos, tex.inputs[0])
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = detail
        tex.inputs["Roughness"].default_value = 0.67
        return tex.outputs[0]

    def mix(src, factor, a, b):
        m = n("ShaderNodeMixRGB")
        m.blend_type = "MULTIPLY"
        m.inputs[0].default_value = factor
        wire(src, m.inputs[1])
        ramp = n("ShaderNodeValToRGB")
        lo, hi = ramp.color_ramp.elements
        lo.position = 0.31
        hi.position = 0.68
        lo.color = (*a, 1)
        hi.color = (*b, 1)
        wire(noise(0.32 if src == base else grain, 4), ramp.inputs[0])
        wire(ramp.outputs[0], m.inputs[2])
        return m.outputs[0]

    local = mix(base, 1, damp, colour)
    finish = mix(local, 0.76, (0.46, 0.43, 0.42), (1.52, 1.46, 1.41))
    wire(finish, target)
    bump = n("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.028
    bump.inputs["Strength"].default_value = 0.42
    norm = bsdf.inputs["Normal"]
    if norm.is_linked:
        wire(norm.links[0].from_socket, bump.inputs["Normal"])
    wire(noise(grain * 1.58, 2), bump.inputs["Height"])
    wire(bump.outputs[0], norm)


def dress(sc):
    street = sc.objects["SM_ValeStreet"]
    land = sc.objects["Land 360 512"]
    surface(land.data.materials[0], (0.78, 0.88, 0.85), 7.85, (0.39, 0.49, 0.37))
    for i in (0, 1, 2, 3):
        surface(street.data.materials[i], (1.15, 1.12, 1.03), 5.49, (0.48, 0.43, 0.37))
    for mat in set(sc.objects["west_6"].data.materials):
        if mat.name.startswith(
            ("CastMineral", "FiredBrick", "ClayTile", "PaintedJoinery")
        ):
            surface(mat, (1.07, 1.034, 0.97), 5.2, (0.64, 0.62, 0.57))
    deps = bpy.context.evaluated_depsgraph_get()

    def heights(obj):
        tree = BVHTree.FromObject(obj, deps)
        m = obj.matrix_world.copy()
        inv = m.inverted()

        def read(x, y):
            h = tree.ray_cast(inv @ Vector((x, y, 13)), Vector((0, 0, -1)), 6)[0]
            return (m @ h).z if h is not None else None

        return read

    elevation, cover = heights(land), heights(street)
    r = Random(820).uniform
    vertices, faces, slots = [], [], []

    def tri(k, a, b, c):
        i = len(vertices)
        vertices.extend((a, b, c))
        faces.append((i, i + 1, i + 2))
        slots.append(k)

    def tuft(x, y, h, k):
        z = elevation(x, y)
        if z is None:
            return
        road = cover(x, y)
        if road is not None and road > z + 0.035:
            return
        if (x - 495) ** 2 + (y - 579.1) ** 2 < 2.85:
            return
        z -= 0.032
        lean = r(-0.04, 0.1)
        for _ in range(7):
            a = r(0, 2 * pi)
            u, v = cos(a), sin(a)
            w = r(0.009, 0.028)
            px = x + u * r(0.016, 0.088)
            py = y + v * r(0.016, 0.088)
            dist = h * r(0.05, 0.75)
            top = z + h * r(0.68, 1.16)
            tri(
                k,
                (px - v * w, py + u * w, z),
                (px + v * w, py - u * w, z),
                (px + lean + dist * u, py + dist * v, top),
            )

    # Drifts, never a continuous strip. Leave the footpath and both gates worn.
    for _ in range(3160):
        x, y = r(459, 540), r(525, 623)
        if 470 < x < 490 and 568 < y < 581:
            continue
        verge = x - 503.5 + 0.214 * (y - 573)
        if abs(verge) < 3.55:
            continue
        if x < 500 and (abs(y - 574) < 1 or abs(y - 560 + 0.05 * (x - 493)) < 1.79):
            continue
        if x > 505 and abs(y - 581.3 + 0.083 * (x - 510)) < 2.21:
            continue
        wild = abs(verge) < 6.7 or (abs(x - 497) < 0.97 and 559 < y < 573)
        if not wild and sin(0.46 * y) + sin(x - 0.63 * y) < r(-1.08, 1.53):
            continue
        h = r(0.13, 0.45) if wild else r(0.11, 0.32)
        k = int(r(0, 4))
        for _ in range(22 if wild else 13):
            tuft(x + r(-0.45, 0.46), y + r(-0.99, 0.99), h * r(0.71, 1.13), k)
    # Churn at the edge of the metalling, irregularly dispersed leaf litter
    # along the kerb and two disturbed wheel runs through the gravel turnout.
    for _ in range(10770):
        y = r(532, 616)
        x = 503.45 - 0.214 * (y - 573)
        if r(0, 1) < 0.67:
            x += (-1 if r(0, 1) < 0.48 else 1) * (
                3.49 + sin(y * 1.33) * 0.18 + r(-0.51, 0.92)
            )
        else:
            x = r(495, 514)
            y = (
                (560.48 if x < 504 else 581.64)
                + r(-0.52, 0.49)
                + (-1 if r(0, 1) < 0.5 else 1) * 1.16
            )
        if sin(0.79 * y) + sin(1.96 * y - 0.39 * x) < r(-1.88, -0.07):
            continue
        z = cover(x, y)
        if z is None or z > 12.13:
            continue
        u, v = r(0.009, 0.092), r(0.029, 0.154)
        z += 0.008
        tri(
            int(r(4, 7)),
            (x - u, y - v, z),
            (x + u, y - v * 0.19, z),
            (x + u * r(-1, 1), y + v, z + r(0.008, 0.042)),
        )
    # Matted perennials underneath the two windows. Dried seed heads
    # and low leaves pick up light from either sky.
    for _ in range(260):
        y = r(570.8, 578.92)
        if 573.1 < y < 575.37:
            continue
        x = r(490.26, 491.04) + 0.08 * sin(7 * y)
        z = elevation(x, y)
        if z is None:
            continue
        h = r(0.14, 0.51)
        for i in range(13):
            a = r(-pi, pi)
            u, v = cos(a), sin(a)
            px, py = x + h * 0.54 * u, y + h * 0.54 * v
            top = z + h * r(0.43, 1.21)
            tri(1, (x, y, z - 0.02), (x + 0.015, y + 0.015, z), (px, py, top))
            tri(
                7 if i % 5 else 8,
                (px - v * 0.06, py + u * 0.06, top - 0.08),
                (px + v * 0.06, py - u * 0.06, top - 0.08),
                (px + u * 0.13, py + v * 0.13, top),
            )
    m = bpy.data.meshes.new("Autumn verge")
    m.from_pydata(vertices, [], faces)
    colours = [
        (0.166, 0.137, 0.058),
        (0.065, 0.079, 0.031),
        (0.118, 0.119, 0.048),
        (0.22, 0.177, 0.084),
        (0.091, 0.065, 0.04),
        (0.043, 0.036, 0.03),
        (0.146, 0.092, 0.041),
        (0.068, 0.092, 0.045),
        (0.256, 0.134, 0.046),
    ]
    for rgb in colours:
        mat = bpy.data.materials.new("Verge")
        mat.use_nodes = True
        node = mat.node_tree.nodes["Principled BSDF"]
        node.inputs["Base Color"].default_value = (*rgb, 1)
        node.inputs["Roughness"].default_value = 0.95
        m.materials.append(mat)
    m.polygons.foreach_set("material_index", slots)
    m.update()
    sc.collection.objects.link(bpy.data.objects.new(m.name, m))
