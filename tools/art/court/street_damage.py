"""Blender source for a Vale facade swap and two ground scars. Metres, Z up.

Only the middle two upper bays of west_6 are authored. Simulation and cover
are unchanged. Keep the parent mesh, all three UV sets and its weather page.
"""

import hashlib
import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Vector, Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court_fbx import write_fbx, save_json  # noqa: E402

PARENT = "SM_Vale_west_6"
PARENT_SHA = "65b4e001bec3a3978e36a7d5fc247641de5fe568c8a23a5e56d7bbb70908da03"
WASH_SHA = "7fb2682e190f565822176310665858d5edd20a3c6fac593d2a3bfc98e398dbc8"
STONE = (0.26, 0.20, 0.15)
BOARD = (0.11, 0.058, 0.028)
BRICK = (0.212, 0.076, 0.039)
TILE = (0.143, 0.052, 0.027)
TAR = (0.044, 0.041, 0.039)
LOAM = (0.088, 0.045, 0.019)
SOD = (0.126, 0.115, 0.043)
# Each plane bounds the material to remove. The lower and upper cuts
# overlap behind the fascia. The gutter comes away with the tiles.
BAY = [
    ((7.35, 0, 0), (1, 0, 0)),
    ((0, 0, 2.96), (0, 0, 1)),
    ((0, 0, 5.64), (0, 0, -1)),
    ((0, -4.53, 0), (0, 1, 0)),
    ((0, -0.48, 0), (0, -1, 0)),
    ((0, -3.56, 2.96), (0, 1, 1.08)),
    ((0, -1.9, 2.96), (0, -1, 1.12)),
    ((0, -3.7, 5.64), (0, 1, -1.28)),
    ((0, -1.39, 5.64), (0, -1, -1.1)),
]
ROOF = [
    ((3.82, 0, 0), (1, 0, 0)),
    ((0, 0, 4.32), (0, 0, 1)),
    ((8.3, -5.96, 0), (0.26, 1, 0)),
    ((8.3, 1.51, 0), (0.35, -1, 0)),
    ((3.82, -3.52, 0), (1.35, 1, 0)),
    ((3.82, -1.24, 0), (1.68, -1, 0)),
    ((0, -4.32, 4.32), (0, 1, 1.34)),
    ((0, -0.62, 4.32), (0, -1, 1.96)),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def original(root):
    f = root / "Intact" / (PARENT + ".fbx")
    if digest(f) != PARENT_SHA or digest(f.with_name("T_Vale_west_6.png")) != WASH_SHA:
        raise ValueError("Unexpected Vale parent or weather atlas")
    bpy.ops.wm.fbx_import(filepath=str(f), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.selected_objects
    if (
        len(ob.data.uv_layers) != 3
        or ob.data.color_attributes["Color"].domain != "CORNER"
    ):
        raise ValueError("Vale parent lost UVs or colour")
    return ob


def cut(mesh, planes):
    """Split first so Blender interpolates weather UVs and corner tint at breaks."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bounds = [(Vector(p), Vector(n).normalized()) for p, n in planes]
    for p, n in bounds:
        bmesh.ops.bisect_plane(
            bm,
            geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
            plane_co=p,
            plane_no=n,
            dist=0.00001,
        )
    inside = [
        f
        for f in bm.faces
        if all((f.calc_center_median() - p).dot(n) > -1e-5 for p, n in bounds)
    ]
    if not inside:
        raise ValueError("No cut")
    bmesh.ops.delete(bm, geom=inside, context="FACES")
    bmesh.ops.delete(
        bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"
    )
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def fracture():
    mat = bpy.data.materials.get("ValeFracture")
    if mat is None:
        mat = bpy.data.materials.new("ValeFracture")
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        col = nt.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Color"
        nt.links.new(col.outputs[0], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.94
    return mat


class Chips:
    """One opaque slot. Corner colours carry exposed material and contact shade."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.vertices = []
        self.faces = []
        self.colors = []

    def point(self, p):
        self.vertices.append(tuple(p))
        return len(self.vertices) - 1

    def face(self, indices, rgb, light=1):
        self.faces.append(indices)
        self.colors.extend([(*(x * light for x in rgb), 1)] * len(indices))

    def block(self, center, size, rgb, rot=(0, 0, 0), rough=0.09):
        basis = Euler(rot).to_matrix()
        base = len(self.vertices)
        rng = self.rng.uniform
        for z in (-1, 1):
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v = Vector(
                    [
                        (s * 0.5 + rng(-rough, rough)) * w
                        for s, w in zip((x, y, z), size)
                    ]
                )
                self.point(Vector(center) + basis @ v)
        tone = rng(0.53, 1.26)
        for f in [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]:
            self.face(tuple(base + i for i in f), rgb, tone * rng(0.76, 1.13))

    def make(self, name):
        m = bpy.data.meshes.new(name)
        m.from_pydata(self.vertices, [], self.faces)
        m.materials.append(fracture())
        attr = m.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
        for loop, col in zip(attr.data, self.colors):
            loop.color = col
        m.update()
        ob = bpy.data.objects.new(name, m)
        bpy.context.collection.objects.link(ob)
        return ob


def interior(broken):
    c = Chips(199)
    r = c.rng.uniform
    # Dark return walls and floor are visible through both openings.
    c.block((3.22, -1, 4.48), (0.15, 10.98, 3.17), (0.173, 0.117, 0.098), rough=0)
    c.block((5.55, -1, 2.85), (4.77, 11.24, 0.15), BOARD, rough=0)
    for y in (-6.42, 2.14):
        c.block((5.5, y, 4.51), (4.89, 0.1, 3.15), STONE, rough=0)
    for j in range(19):
        z = 3.04 + j * 0.139
        # Stagger exposed brickwork at the two edges of the missing plaster.
        for sign in [-1, 1]:
            w = min(2.025, (1.06 if sign < 0 else 0.61) + (z - 2.96) * 1.1)
            if broken:
                w = max(
                    w,
                    min(
                        (3.46 if sign < 0 else 4.01),
                        1.81 + (z - 4.32) * (1.34 if sign < 0 else 1.96),
                    ),
                )
            else:
                w = min(w, 1.13 + (5.64 - z) * 1.19)
            y = -2.5 + sign * (w + r(-0.19, 0.01))
            c.block(
                (8.16, y, z),
                (0.422, r(0.19, 0.42), 0.14),
                c.rng.choice((BRICK, BRICK, STONE)),
                (0, r(-0.1, 0.1), r(-0.18, 0.18)),
            )
    for i in range(14):
        c.block(
            (8.14, -3.72 + i * 0.176, 3.0 + r(-0.04, 0.09)), (0.45, 0.18, 0.16), BRICK
        )
    if broken:
        # Broken tile courses meet the surviving pitch. End the laths at
        # different lengths, with a few hanging across the open room.
        for row in range(24):
            x = 3.84 + 0.204 * row
            z = 8.83 - 0.566 * (x - 3.33)
            left = max(-5.96 - (x - 8.3) * 0.26, -3.52 - (x - 3.82) * 1.35)
            right = min(1.51 + (x - 8.3) * 0.35, -1.24 + (x - 3.82) * 1.68)
            for sign, edge in [(-1, left), (1, right)]:
                for j in range(c.rng.choice((1, 1, 2, 2, 3, 4))):
                    end = edge - sign * (j * 0.226 - 0.11)
                    c.block(
                        (x, end, z - 0.026 * j * j),
                        (0.318, 0.253, 0.079),
                        c.rng.choice((TILE, BOARD, TILE)),
                        (sign * j * 0.148, r(0.4, 0.7), r(-0.19, 0.19)),
                        0.06,
                    )
                if row % 3 == 1:
                    length = r(0.68, 1.91)
                    c.block(
                        (x, edge - sign * (length * 0.5 - 0.15), z - 0.27),
                        (0.10, length, 0.096),
                        BOARD,
                        (sign * r(0.05, 0.49), 0.52, r(-0.06, 0.09)),
                        0.025,
                    )
        for i in range(15):
            x = r(3.73, 4.08)
            c.block(
                (x, -3.9 + i * 0.22, 8.77 - 0.56 * (x - 3.33)),
                (0.69, 0.22, 0.086),
                TILE,
                (r(-0.22, 0.1), r(0.42, 0.71), r(-0.14, 0.07)),
            )
        # A broken floor at loft level. The last truss sags into the room.
        for i in range(8):
            length = r(1, 3.34)
            c.block(
                (3.32 + length * 0.48, -5.15 + 0.71 * i, 5.66 - r(0, 0.58)),
                (length, 0.19, 0.17),
                BOARD,
                (0, r(0.04, 0.63), 0.09),
                0.02,
            )
        for i in range(3):
            c.block(
                (5.98, -3.41 + 0.29 * i, 4.81),
                (5.2, 0.22, 0.23),
                c.rng.choice((BOARD, TILE)),
                (0.32, 0.67 + i * 0.05, r(-0.43, 0.65)),
                0.028,
            )
        for i in range(10):
            length = r(0.64, 2.9)
            pitch = r(0.54, 0.89)
            c.block(
                (
                    3.61 + length * 0.5 * math.cos(pitch),
                    -4.77 + i * 0.55,
                    8.57 - length * 0.5 * math.sin(pitch),
                ),
                (length, 0.108, 0.16),
                BOARD,
                (0, pitch, r(-0.08, 0.08)),
                0.02,
            )
        for i in range(75):
            c.block(
                (r(4.1, 7.9), r(-5.5, 1.1), r(2.99, 3.26)),
                (r(0.26, 0.86), 0.25, 0.17),
                c.rng.choice((BRICK, BOARD, TILE, STONE)),
                (r(-0.6, 0.6), r(-0.35, 0.35), r(-3, 3)),
            )
        for i in range(7):
            c.block(
                (r(5.1, 7.7), r(-5.0, 0.7), r(3.28, 3.85)),
                (r(1, 3), 0.17, 0.16),
                BOARD,
                (0.2, r(-0.6, 0.6), r(-2, 2)),
            )
    return c.make("West6Splinters")


def damaged(parent, broken):
    mesh = parent.data.copy()
    ob = bpy.data.objects.new(PARENT + ("_OpenRoof" if broken else "_OpenBay"), mesh)
    bpy.context.collection.objects.link(ob)
    cut(mesh, BAY)
    if broken:
        cut(mesh, ROOF)
    parts = interior(broken)
    bpy.ops.object.select_all(action="DESELECT")
    for part in (parts, ob):
        part.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    return ob


def scar(road, distant=False):
    c = Chips(179 if road else 181)
    r = c.rng.uniform
    choose = c.rng.choice
    radius = 1.16 if road else 1.5
    # Dark recessed-looking bed and upturned lip. No depression in the level,
    # no geometry beneath the pavement required for the illusion of depth.
    rings = [
        (0.11, 0.01),
        (0.47, 0.024),
        (0.68, 0.09),
        (0.83, 0.19),
        (0.96, 0.091),
        (1.15, -0.03),
    ]
    count = 73
    last = None
    outline = [
        1 + 0.103 * math.sin(i * math.tau * 5 / count) + r(-0.117, 0.122)
        for i in range(count)
    ]
    for j, (d, h) in enumerate(rings):
        row = []
        for i in range(count):
            a = math.tau * i / count
            s = radius * outline[i] * d * r(0.95, 1.05)
            row.append(
                c.point((s * math.cos(a), s * 0.87 * math.sin(a), h * r(0.53, 1.46)))
            )
        if last is None:
            c.face(row, (0.009, 0.006, 0.004))
        else:
            for i in range(count):
                q = (last[i - 1], row[i - 1], row[i], last[i])
                col = (TAR if road else LOAM) if j < 5 else (TAR if road else SOD)
                for f in (q[:3], (q[0], q[2], q[3])):
                    c.face(
                        f, col, r(0.66, 1.38) * (0.23, 0.22, 0.53, 0.87, 1.1, 0.91)[j]
                    )
        last = row
    for i in range(354):
        a = r(0, math.tau)
        d = 0.72 + 2.55 * c.rng.random() ** 3.6
        s = r(0.047, 0.34) * min(1, 1 / d**1.63)
        rgb = choose((TAR, TAR, STONE, LOAM) if road else (SOD, LOAM, LOAM, LOAM))
        # Consume the same random sequence at each level. Omit complete
        # chips below the visibility threshold, preserving the original bed.
        target = c
        if distant and s < 0.255:
            target = Chips(0)
            target.rng = c.rng
        target.block(
            (
                radius * d * math.cos(a),
                0.87 * radius * d * math.sin(a),
                0.016 + max(0, 1.04 - d) * 0.43,
            ),
            (s, s * r(0.29, 0.93), s * (0.22 if road else 0.7)),
            rgb,
            (r(-0.51, 0.51), r(-0.54, 0.54), a),
            0.23,
        )
    if road and not distant:
        for i in range(10):
            a = i * math.tau / 10 + r(-0.25, 0.25)
            p = Vector((0.88 * math.cos(a), 0.88 * math.sin(a), 0.017))
            for j in range(c.rng.randint(3, 9)):
                b = a + r(-0.61, 0.61)
                v = Vector((math.cos(b), math.sin(b), 0)) * r(0.14, 0.42)
                c.block(
                    p + v * 0.5,
                    (v.length + 0.027, 0.044 / (1 + j * 0.4), 0.012),
                    (0.009, 0.007, 0.006),
                    (0, 0, b),
                )
                p += v
    return c.make(
        "SM_Vale_"
        + ("FracturedRoad" if road else "TornVerge")
        + ("_Far" if distant else "")
    )


def export(root):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parent = original(root)
    dest = root / "StreetDamage" / "Kit"
    info = json.loads((root / "Intact" / (PARENT + ".json")).read_text())
    weather = info["weather"]
    if (
        info["sha256"] != PARENT_SHA
        or weather["sha256"] != WASH_SHA
        or weather["file"] != "T_Vale_west_6.png"
        or weather["uv"] != 2
    ):
        raise ValueError("Unexpected original sidecar")
    dest.mkdir(parents=True, exist_ok=False)
    records = []
    for broken in (False, True):
        ob = damaged(parent, broken)
        records.append(
            write_fbx(ob, dest, parent=PARENT_SHA, plot="west_6", weather=weather)
        )
    for road in (True, False):
        records.append(
            write_fbx(scar(road), dest, surface="asphalt" if road else "turf")
        )
    save_json(dest / "street.json", dict(parent=PARENT_SHA, meshes=records))


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
