"""Render the fixed Vale surface layer with softer lawn and drive joins in Cycles."""

from pathlib import Path
from math import sin, cos, tau
from random import Random
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_take_stage import build, deps, sun, record
from junction_clock import VIEWS, SKIES
import json


def lawn(sc):
    # Reuse the non-repeating parcel and scan UVs. The albedo already
    # encodes the patch contrast, which the earlier overlay doubled up.
    mat = sc.objects["Land 360 512"].data.materials[0]
    t = mat.node_tree
    n = t.nodes.new
    wire = t.links.new
    bs = t.nodes["Principled BSDF"]
    pos = t.nodes["Geometry"].outputs["Position"]

    def ramp(src, a, b, low=0.28, high=0.71):
        c = n("ShaderNodeValToRGB")
        left, right = c.color_ramp.elements
        left.position, right.position = low, high
        left.color = (*a, 1)
        right.color = (*b, 1)
        wire(src, c.inputs[0])
        return c.outputs[0]

    def noise(scale):
        m = n("ShaderNodeTexNoise")
        wire(pos, m.inputs[0])
        m.inputs["Scale"].default_value = scale
        m.inputs["Detail"].default_value = 4.85
        return m.outputs[0]

    def mix(a, b, weight, mode="MIX"):
        node = n("ShaderNodeMixRGB")
        node.blend_type = mode
        wire(a, node.inputs[1])
        wire(b, node.inputs[2])
        if isinstance(weight, float):
            node.inputs[0].default_value = weight
        else:
            wire(weight, node.inputs[0])
        return node.outputs[0]

    old = bs.inputs["Base Color"].links[0].from_socket
    # Avoid overwriting the existing brown soil and muddy wheel runs.
    texture = t.nodes["Image Texture.004"].outputs[0]
    rgb = n("ShaderNodeSeparateColor")
    wire(texture, rgb.inputs[0])
    m = n("ShaderNodeMath")
    m.operation = "SUBTRACT"
    wire(rgb.outputs[1], m.inputs[0])
    wire(rgb.outputs[2], m.inputs[1])
    g = n("ShaderNodeMath")
    g.operation = "SUBTRACT"
    wire(rgb.outputs[1], g.inputs[0])
    wire(rgb.outputs[0], g.inputs[1])

    def remap(src, lo, hi):
        scale = n("ShaderNodeMapRange")
        wire(src, scale.inputs[0])
        scale.inputs[1].default_value = lo
        scale.inputs[2].default_value = hi
        return scale.outputs[0]

    grass = mix(
        remap(g.outputs[0], -0.024, 0.009),
        remap(m.outputs[0], 0.017, 0.057),
        0.63,
        "MULTIPLY",
    )
    pasture = ramp(noise(0.044), (0.039, 0.074, 0.024), (0.131, 0.154, 0.060))
    # Keep mown ground distinct from rough pasture and leave the scan
    # visible between longer blades. Use world metres on both land tiles.
    scan = t.nodes["Color Ramp"].outputs[0]
    cut = ramp(noise(0.56), (0.71, 0.78, 0.81), (1.37, 1.25, 1.19))
    pasture = mix(pasture, cut, 0.74, "MULTIPLY")
    pasture = mix(pasture, scan, 0.79, "OVERLAY")
    grain = ramp(noise(5.85), (0.55, 0.58, 0.47), (1.45, 1.39, 1.36))
    pasture = mix(pasture, grain, 0.79, "MULTIPLY")
    pasture = mix(old, pasture, 0.56)
    wire(mix(old, pasture, grass), bs.inputs["Base Color"])


def shoulder(sc):
    """Wear the gravel into the soil on the outer edges of each gate."""
    mat = sc.objects["SM_ValeStreet"].data.materials[1]
    graph = mat.node_tree
    new = graph.nodes.new
    wire = graph.links.new
    base = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED").inputs[
        "Base Color"
    ]
    source = base.links[0].from_socket
    p = new("ShaderNodeNewGeometry").outputs["Position"]
    split = new("ShaderNodeSeparateXYZ")
    wire(p, split.inputs[0])
    x, y = split.outputs[:2]

    def op(kind, a, b):
        n = new("ShaderNodeMath")
        n.operation = kind
        for i, f in enumerate((a, b)):
            if isinstance(f, float):
                n.inputs[i].default_value = f
            else:
                wire(f, n.inputs[i])
        return n.outputs[0]

    noise = new("ShaderNodeTexNoise")
    wire(p, noise.inputs[0])
    noise.inputs["Scale"].default_value = 1.32
    noise.inputs["Detail"].default_value = 4.9
    grain = noise.outputs[0]
    west = op("SUBTRACT", 500.7, x)
    east = op("SUBTRACT", x, 509.7)
    wobble = op("MULTIPLY", op("SUBTRACT", grain, 0.5), 4.18)
    worn = op("MULTIPLY", op("ADD", op("MAXIMUM", west, east), wobble), 0.34)
    edge = op("MULTIPLY", op("LESS_THAN", y, 567.0), op("GREATER_THAN", y, 556.5))
    mask = op("MULTIPLY", edge, worn)
    colour = new("ShaderNodeValToRGB")
    a, b = colour.color_ramp.elements
    a.position, b.position = 0.31, 0.68
    a.color = (0.033, 0.029, 0.016, 1)
    b.color = (0.101, 0.083, 0.052, 1)
    wire(grain, colour.inputs[0])
    mix = new("ShaderNodeMixRGB")
    wire(mask, mix.inputs[0])
    wire(source, mix.inputs[1])
    wire(colour.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], base)


def crossing(sc):
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def hit(ob):
        world = ob.matrix_world.copy()
        inv = world.inverted()
        tree = BVHTree.FromObject(ob, depsgraph)

        def z(x, y):
            p, _, i, _ = tree.ray_cast(
                inv @ Vector((x, y, 12.75)), Vector((0, 0, -1)), 4
            )
            if p is None:
                return 0, -1
            return (world @ p).z, ob.data.polygons[i].material_index

        return z

    ground, other, edge, road = [
        hit(sc.objects[name])
        for name in ("Land 360 512", "Land 512 512", "Kerb bank", "SM_ValeStreet")
    ]

    def grade(x, y):
        z, k = road(x, y)
        return max(z, ground(x, y)[0], other(x, y)[0], edge(x, y)[0]), k

    rng = Random(61766)
    u = rng.uniform
    vertices, triangles, colours = [], [], []

    def tri(i, a, b, c):
        triangles.append(tuple(range(len(vertices), len(vertices) + 3)))
        vertices.extend((a, b, c))
        colours.append(i)

    # Aggregate is pulled along two sinuous worn runs through the gate.
    # Sparse ballast either side interrupts the hard apron silhouette.
    for west in [False, True]:
        for _ in range(16400):
            x = u(480, 500.5) if west else u(509, 531)
            lane = 560.35 - (x - 496) * 0.049 if west else 562.13 + (x - 512) * 0.068
            lane += 0.16 * sin(0.54 * x) + 0.046 * sin(x * 2)
            w = u(-2.14, 2.14)
            y = lane + w
            r = abs(abs(w) - 0.92)
            z, k = grade(x, y)
            if z == 0 or k not in [-1, 1]:
                continue
            fade = (
                min(1, (x - 480) / 6, (500.5 - x) / 3)
                if west
                else min(1, (531 - x) / 6, (x - 509) / 2.9)
            )
            shoulder = abs(x - (498 if west else 512.85))
            scatter = 0.4 / (0.7 + shoulder) + 0.015
            if rng.random() < fade * (max(0, 1 - r / 0.34) + scatter):
                length = u(0.025, 0.123)
                width = u(0.013, 0.059)
                q = z + u(0.005, 0.012)
                tri(
                    rng.choice([4, 4, 5, 6, 9, 10]),
                    (x - length, y - width, q),
                    (x + length, y + u(-width, width), q + 0.004),
                    (x - u(-length, length), y + width, q + u(0.002, 0.009)),
                )
            elif (
                k == -1
                and r > 0.33
                and rng.random() < fade * (0.067 + 0.23 / (0.5 + shoulder))
            ):
                height = u(0.058, 0.147) if abs(w) < 0.61 else u(0.082, 0.259)
                for _ in range(10):
                    a = u(0, tau)
                    dx, dy = cos(a), sin(a)
                    px = x + u(-0.087, 0.087)
                    py = y + u(-0.087, 0.087)
                    tri(
                        rng.randrange(4),
                        (px - 0.023 * dy, py + 0.023 * dx, z - 0.045),
                        (px + 0.023 * dy, py - 0.023 * dx, z - 0.045),
                        (
                            px + 0.072 * dx + 0.03,
                            py + 0.072 * dy,
                            z + height * u(0.5, 1.17),
                        ),
                    )
    # Partial strips of uncut grass along the fence and on the outer
    # side of the path. Keep the crossing and moving ruts free.
    for _ in range(5100):
        x, y = u(485, 529), u(553, 599)
        if 490 < x < 499 and 572.9 < y < 575.1:
            continue
        dx = x - 503.45 + 0.214 * (y - 573)
        band = min(
            abs(dx - 6),
            abs(dx + 5),
            abs(y - 554.9),
            abs(x - 497.1) if 564 < y < 572 else 50,
        )
        span = (
            0.6 * sin(x * 0.68 + y * 0.47)
            + 0.27 * sin(y * 1.46 - x * 0.24)
            + 0.44 * sin(x * 1.24)
        )
        if span < u(-0.72, 0.86) + 0.85 * min(1, band) or abs(dx) < 3.97:
            continue
        if x > 503 and (
            abs(y - 581.3 + 0.083 * (x - 510)) < 2.28 or abs(y - 562.2) < 2.07
        ):
            continue
        if x < 503 and abs(y - 560.35) < 2.37:
            continue
        if (x - 495) ** 2 + (y - 579.1) ** 2 < 6:
            continue
        for _ in range(17):
            xx = x + u(-0.39, 0.39)
            yy = y + u(-0.73, 0.73)
            z, k = grade(xx, yy)
            if not z or k != -1:
                continue
            height = u(0.096, 0.215) * (0.66 + min(1, span))
            for _ in range(6):
                a = u(0, tau)
                vx, vy = 0.024 * cos(a), 0.024 * sin(a)
                px = xx + u(-0.104, 0.104)
                py = yy + u(-0.104, 0.104)
                tri(
                    rng.choice([0, 1, 1, 2, 3]),
                    (px - vy, py + vx, z - 0.031),
                    (px + vy, py - vx, z - 0.031),
                    (px + 0.05 + vx * 3, py + vy * 3, z + height * u(0.47, 1.14)),
                )
    m = bpy.data.meshes.new("Wheel wear at the two entrances")
    m.from_pydata(vertices, [], triangles)
    for mat in sc.objects["Autumn verge"].data.materials:
        m.materials.append(mat)
    for shade in [(0.066, 0.055, 0.034), (0.097, 0.087, 0.074)]:
        mat = bpy.data.materials.new("Broken gravel")
        mat.use_nodes = True
        bs = mat.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = (*shade, 1)
        bs.inputs["Roughness"].default_value = 0.95
        m.materials.append(mat)
    m.polygons.foreach_set("material_index", colours)
    m.update()
    sc.collection.objects.link(bpy.data.objects.new(m.name, m))
    print("Crossing", len(triangles), flush=True)


def draw(court, h, folder, skies):
    if h not in VIEWS or not skies or not set(skies) <= set(SKIES):
        raise ValueError("Camera or lighting")
    folder.mkdir()
    sc, pose = build(court, h, 9)
    pose(0)
    lawn(sc)
    shoulder(sc)
    crossing(sc)
    for sky in skies:
        sun(sc, sky)
        sc.view_layers[0].update()
        rec = record(sc, h)
        (folder / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")
        sc.render.filepath = str(folder / (sky + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)


if __name__ == "__main__":
    court, vehicle, street, fire, out, h, *skies = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.append(str(Path(fire).resolve(strict=True)))
    deps(Path(vehicle).resolve(strict=True), Path(street).resolve(strict=True))
    draw(Path(court).resolve(strict=True), int(h), Path(out).resolve(), skies)
