"""Late-autumn field dressing. Metre units, local +X downwind, linear vertex paint."""

from math import cos, pi, sin, sqrt
from random import Random
from pathlib import Path
import sys

import numpy as np

UP = np.array((0.0, 0.0, 1.0))
KINDS = ("Bent", "Straw", "Seed", "Trash", "Thorn", "Briar")


def names():
    return [f"SM_Reed_{kind}_{i}" for kind in KINDS for i in range(2)]


def ray(a):
    return np.array((cos(a), sin(a), 0.0))


class Clump:
    def __init__(self, kind, index):
        self.rng = Random(f"Reed/{kind}/{index}")
        self.r = self.rng.uniform
        self.kind = kind
        self.xyz = []
        self.paint = []
        self.faces = []
        self.thin = []

    def strip(self, points, edges, colour, factors, *, woody=False):
        # Alternate sides share vertices so the bend catches a continuous highlight.
        start = len(self.xyz)
        for k, (p, e, f) in enumerate(zip(points, edges, factors, strict=True)):
            self.xyz.extend((p - e, p + e))
            self.thin.extend((not woody, not woody))
            self.paint.extend((colour * f, colour * f * 0.91))
            j = start + 2 * k
            if k:
                self.faces.extend(((j - 2, j - 1, j), (j, j - 1, j + 1)))

    def blades(self):
        long = self.kind in ("Bent", "Straw")
        hay = self.kind in ("Trash", "Straw")
        base = np.array((0.27, 0.19, 0.084) if hay else (0.108, 0.131, 0.042))
        # Last season's standing stems along field edges, lodged straw in the
        # harvested strips. Short green tillers emerge in narrow drills.
        count = 11 if long else 7
        for i in range(count):
            centre = ray(i * 2.4) * sqrt(self.r(0, 1)) * np.array((0.47, 0.39 if long else 0.074, 0))
            dry = hay or self.r(0, 1) < (0.25 if long else 0.11)
            h = self.r(0.27, 0.68) if long else self.r(0.09, 0.22)
            colour = (np.array((0.28, 0.204, 0.106)) if dry else base) * self.r(0.57, 1.13)
            for j in range(6 if long else 3):
                direction = ray(self.r(0, 2 * pi))
                p = centre + direction * self.r(0.005, 0.092) - 0.035 * UP
                q = self.r(0.68, 1.19) * h
                lean = (0.46 * direction + np.array((0.45, 0.085, 0))) * q
                if self.kind == "Trash" and j == 0:
                    lean = direction * 0.35
                    q = 0.064
                middle = p + 0.26 * lean + 0.61 * q * UP
                tip = p + lean + q * UP
                w = ray(self.r(0, pi)) * self.r(0.012, 0.036)
                self.strip(
                    [p, middle, tip], [w, 0.86 * w + 0.009 * UP, 0.075 * w], colour, (0.13, 0.74, 1.21)
                )
                if dry and long and j == 0:
                    ear = 0.08 * lean + 0.114 * UP
                    self.strip(
                        [tip - 0.08 * ear, tip + 0.48 * ear, tip + ear],
                        [w * 0.1, w * 0.71, w * 0.14],
                        colour,
                        (0.74, 1.32, 1.19),
                    )

    def thorn(self):
        # Spray structure in place of a closed shrub hull. Dark woven canes
        # underneath, irregular fans of last leaves at the ends of the shoots.
        thorn = self.kind == "Thorn"
        wood = np.array((0.094, 0.061, 0.037))
        old = np.array((0.158, 0.091, 0.035))
        leaf = np.array((0.109, 0.105, 0.042))
        for i in range(17):
            a = 2.4 * i + self.r(-0.34, 0.34)
            axis = ray(a)
            cross = ray(a + 0.5 * pi)
            fan = self.r(0.25, 1.02)
            root = axis * self.r(0.04, 0.27) - 0.09 * UP
            height = self.r(0.66, 1.42) * (1.0 - 0.32 * fan)
            elbow = root + axis * 0.35 * fan + UP * height * 0.77
            end = root + axis * fan + UP * height
            width = cross * self.r(0.013, 0.031)
            self.strip([root, elbow, end], [width, 0.68 * width, 0.19 * width], wood, (0.29, 0.63, 1.18), woody=True)
            for j in range(6):
                anchor = elbow + (end - elbow) * self.r(0.03, 1.0)
                branch = axis * self.r(-0.24, 0.31) + cross * self.r(-0.42, 0.42) + UP * self.r(-0.32, 0.34)
                tip = anchor + branch
                w = 0.01 * ray(self.r(0, pi))
                self.strip([anchor, tip], [w, 0.31 * w], wood, (0.54, 1.1), woody=True)
                tone = (leaf if self.r(0, 1) < (0.19 if thorn else 0.64) else old) * self.r(0.49, 1.13)
                for k in range(6):
                    d = self.r(0, 2 * pi)
                    p = anchor + branch * self.r(0.12, 1.04)
                    sweep = ray(d) * self.r(0.09, 0.22) + UP * self.r(-0.17, 0.11)
                    spread = ray(d + pi * 0.5) * self.r(0.034, 0.082) + UP * self.r(-0.041, 0.041)
                    # A folded spray, dark near the wood and catching light at its rim.
                    self.strip(
                        [p, p + sweep * 0.56 + 0.026 * UP, p + sweep],
                        [spread * 0.29, spread, 0.19 * spread],
                        tone,
                        (0.24, 0.63 + 0.44 * p[2], 1.18),
                    )

    def build(self):
        if self.kind in ("Thorn", "Briar"):
            self.thorn()
        else:
            self.blades()
        return np.array(self.xyz), np.array(self.faces), np.array(self.paint)


def export(folder):
    import bpy

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from combat_export import array_mesh
    from court_fbx import write_fbx, save_json
    from wreck_lod import load

    folder.mkdir()
    rows = []
    for name in names():
        _, _, kind, i = name.split("_")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj = array_mesh(name, [Clump(kind, int(i)).build()], "Reed")
        for corner in obj.data.uv_layers.active.data:
            corner.uv *= 5
        row = write_fbx(obj, folder)
        load(folder / (name + ".fbx"), row)
        rows.append(row)
    save_json(folder / "reed.json", rows)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
