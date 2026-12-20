"""Cut one run-20 ground floor, keeping the imported wall UVs and the original pivot."""

from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "unreal"))
import building_r20 as r20

SOURCE = {
    "village_house_1": "e69a95eeb8e13259ae2c999b76bcb025e3ae9fb7ae46eebd3a80c1707443cb9a",
    "farmhouse": "4cba07ebfee61d573f4fbe122cd2e536f12e07167a13c168c105ed0d63356f84",
}
VALE = {"village_house_1": ("west_2",), "farmhouse": ("orchard_farm_home", "dairy_home", "mill_home")}
MAPS = Path(__file__).resolve().parents[3] / "data/maps"
HEIGHT = 2.68
LIME, TILE, BRICK, BOARD, METAL, STONE, FRAME, GLASS = r20.SETS


@dataclass(frozen=True)
class Plan:
    name: str
    corners: tuple
    cx: float
    cy: float
    fall: str

    @property
    def width(self):
        return max(x for x, y in self.corners)

    @property
    def split(self):
        return 0.5 * max(y for x, y in self.corners)

    @property
    def sign(self):
        return 1 if self.fall == "low" else -1

    @property
    def asset(self):
        return f"SM_{self.name}_s3_{self.fall}"

    def kept(self, y):
        """Metres into the surviving side. The split goes through the bounds, not the pivot."""
        return self.sign * (y - self.split)

    def to_glb(self, p):
        return p[0] - self.cx, p[2], self.cy - p[1]

    def sockets(self):
        return [
            [-100 * self.cx, 100 * (self.cy - 2 * self.split), 0],
            [100 * (self.width - self.cx), 100 * self.cy, 0],
        ]

    def strips(self):
        """Vertical strips of the L, each with one south and one north limit."""
        xs = sorted(set(x for x, y in self.corners))
        for lo, hi in zip(xs, xs[1:]):
            ys = [p[1] for p, q in self.edges() if min(p[0], q[0]) <= lo and max(p[0], q[0]) >= hi]
            if len(ys) != 2 or not min(ys) < self.split < max(ys):
                raise ValueError("Expected the surveyed L with a shared cross-cut")
            yield lo, hi, min(ys), max(ys)

    def edges(self):
        return zip(self.corners, self.corners[1:] + self.corners[:1])


def survey(name, fall):
    if name not in SOURCE or fall not in ("low", "high"):
        raise ValueError("Unknown state-3 kit")
    outline = None
    for folder, ids in (("greybox_01", (name,)), ("brodek_vale", VALE[name])):
        features = json.loads((MAPS / folder / "map.json").read_bytes())["features"]
        for key in ids:
            (poly,) = [r["polygon"] for r in features if r["id"] == key and r["type"] == "building"]
            a = np.asarray(poly, dtype=float)
            a -= a.min(axis=0)
            if outline is None:
                outline = a
            if not np.array_equal(a, outline):
                raise ValueError(f"Footprint changed for {key}")
    b = np.roll(outline, -1, axis=0)
    w = outline[:, 0] * b[:, 1] - outline[:, 1] * b[:, 0]
    if w.sum() <= 0 or len(w) != 6 or outline[:, 0].max() < outline[:, 1].max():
        raise ValueError("Expected a counterclockwise east-west L")
    cx, cy = np.sum((outline + b) * w[:, None], axis=0) / (3 * w.sum())
    plan = Plan(name, tuple(map(tuple, outline.tolist())), float(cx), float(cy), fall)
    if len(list(plan.strips())) != 2:
        raise ValueError("Unexpected house wings")
    return plan


def clip(poly, axis, bound, sign):
    """Half-space clip all vertex channels together, including the original grime atlas."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = sign * (a[axis] - bound), sign * (b[axis] - bound)
        if da >= 0:
            out.append(a)
        if da * db < 0:
            out.append(a + da / (da - db) * (b - a))
    return out


def repair_uv(tri):
    # Some original reveals project to a line or a single texel. Use a
    # planar metre repeat there so the normal map has a valid tangent.
    uv = tri[:, 6:8]
    a, b = uv[1:] - uv[0]
    if abs(a[0] * b[1] - a[1] * b[0]) < 1.0e-8:
        c, d = tri[1:, :3] - tri[0, :3]
        axis = np.argmax(np.abs(np.cross(c, d)))
        uv[:] = np.delete(tri[:, :3], axis, axis=1)


def retain(mesh, data):
    plan = mesh.plan
    if sha256(data).hexdigest() != SOURCE[plan.name]:
        raise ValueError("Unrecognised intact house")
    doc, binary = r20._glb_parts(data)
    for prim in doc["meshes"][0]["primitives"]:
        mat = doc["materials"][prim["material"]]["name"]
        if mat in (GLASS, TILE, METAL):
            continue
        attrs = prim["attributes"]
        table = np.column_stack(
            [
                r20._read_accessor(doc, binary, attrs[key])
                for key in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0")
            ]
        )
        # Coordinates stay in file space (east, up, south). All glass leaves
        # on collapse. Window sockets are copied independently below.
        ids = np.asarray(r20._read_accessor(doc, binary, prim["indices"])).reshape(-1, 3)
        for tri in table[ids]:
            if tri[:, 1].min() >= HEIGHT:
                continue
            # The village wing's roof overhang and two awning brackets
            # just graze the cut. Neither has a roof to hang from now.
            if (
                plan.name == "village_house_1"
                and mat in (BOARD, FRAME)
                and tri[:, 1].min() > 2.1
                and tri[:, 1].max() > 2.45
            ):
                continue
            repair_uv(tri)
            poly = clip(list(tri), 1, HEIGHT, -1)
            poly = clip(poly, 2, plan.cy - plan.split, -plan.sign)
            for v in poly:
                d = abs(plan.cy - plan.split - v[2])
                # Dust-covered base and dark joints at the new fracture.
                scar = min(1.0, d / 1.45, (v[1] + 0.33) / 1.22, (HEIGHT - v[1] + 0.07) / 0.48)
                v[10:] *= 0.31 + 0.61 * scar
                v[3:6] /= max(1.0e-8, np.linalg.norm(v[3:6]))
            mesh.polygon(mat, poly)
    windows = []
    for name, pos, yaw, size in r20.window_sockets(r20.glazing_panes(data)):
        gap = plan.kept(plan.cy - pos[1] / 100)
        radius = abs(math.cos(math.radians(yaw))) * size[0] * 0.5
        if gap > radius + 0.06 and pos[2] * 0.01 + size[2] * 0.5 < HEIGHT:
            windows.append([list(pos), yaw, list(size)])
    return windows


def normal(a):
    return a / np.linalg.norm(a)


class Mesh:
    """Triangles in glTF axes. New construction uses east, north, up in local metres."""

    def __init__(self, plan):
        self.plan = plan
        self.rows = {}

    def polygon(self, mat, vertices):
        for j in range(1, len(vertices) - 1):
            a, b, c = vertices[0], vertices[j], vertices[j + 1]
            cross = np.cross(b[:3] - a[:3], c[:3] - a[:3])
            if cross @ cross > 1.0e-13:
                self.rows.setdefault(mat, []).extend((a, b, c))

    def face(self, mat, pts, tint, repeat=1.0):
        world = np.array([self.plan.to_glb(p) for p in pts])
        a, b, c = world[:3]
        n = normal(np.cross(b - a, c - a))
        u = normal(b - a)
        v = np.cross(n, u)
        uv = world @ np.stack([u, -v]).T / repeat
        colour = np.broadcast_to(tint, (3,))
        self.polygon(mat, [np.concatenate((p, n, tex, [0.998, 0.998], colour)) for p, tex in zip(world, uv)])

    def block(self, mat, centre, size, tint, yaw=0.0, pitch=0.0, roll=0.0, bite=0.0):
        # Local x follows the timber. Pitch tilts the long axis up.
        a, b = math.cos(yaw), math.sin(yaw)
        c, d = math.cos(pitch), math.sin(pitch)
        along = np.array((a * c, b * c, d))
        side = np.array((-b, a, 0.0))
        side = side * math.cos(roll) + np.cross(along, side) * math.sin(roll)
        up = np.cross(along, side)
        axes = np.array([along, side, up]) * np.asarray(size)[:, None] * 0.5
        corners = np.array(
            [
                [-1, -1, -1],
                [1, -1, -1],
                [1, 1, -1],
                [-1, 1, -1],
                [-1, -1, 1],
                [1, -1, 1],
                [1, 1, 1],
                [-1, 1, 1],
            ],
            float,
        )
        corners[[2, 6], 0] -= bite
        corners[[4, 7], 0] += 0.38 * bite
        p = centre + corners @ axes
        for order in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face(mat, p[list(order)], tint, 0.77 if mat != BOARD else 1.24)

    def encode(self):
        blob, views, access, prims, mats = bytearray(), [], [], [], []

        def add(values, shape):
            vals = np.ascontiguousarray(values, dtype="<u4" if shape == "SCALAR" else "<f4")
            if not np.isfinite(vals).all():
                raise ValueError("Nonfinite building data")
            views.append(dict(buffer=0, byteOffset=len(blob), byteLength=vals.nbytes))
            blob.extend(vals.tobytes())
            item = dict(
                bufferView=len(views) - 1,
                componentType=5125 if shape == "SCALAR" else 5126,
                count=len(vals),
                type=shape,
            )
            if shape == "VEC3":
                item.update(min=vals.min(0).tolist(), max=vals.max(0).tolist())
            access.append(item)
            return len(access) - 1

        for name, verts in self.rows.items():
            vals, ids = np.unique(np.asarray(verts, dtype="<f4"), axis=0, return_inverse=True)
            attrs = {
                key: add(vals[:, start:stop], fmt)
                for key, start, stop, fmt in (
                    ("POSITION", 0, 3, "VEC3"),
                    ("NORMAL", 3, 6, "VEC3"),
                    ("TEXCOORD_0", 6, 8, "VEC2"),
                    ("TEXCOORD_1", 8, 10, "VEC2"),
                    ("COLOR_0", 10, 13, "VEC3"),
                )
            }
            prims.append(dict(attributes=attrs, indices=add(ids.ravel(), "SCALAR"), material=len(mats)))
            mats.append(dict(name=name))
        name = self.plan.asset
        doc = dict(
            asset=dict(version="2.0"),
            scene=0,
            scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name=name)],
            meshes=[dict(name=name, primitives=prims)],
            materials=mats,
            buffers=[dict(byteLength=len(blob))],
            bufferViews=views,
            accessors=access,
        )
        meta = json.dumps(doc, separators=(",", ":")).encode("ascii")
        meta += b" " * (-len(meta) % 4)
        return (
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(blob), len(meta), b"JSON")
            + meta
            + struct.pack("<I4s", len(blob), b"BIN\0")
            + blob
        )
