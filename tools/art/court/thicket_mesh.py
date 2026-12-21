"""West lane. Overlapping lobes on a shared twig and the same oak after a fall."""

from math import cos, sin
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alder_mesh import Crown, export
from bough import Z, unit


class Oak(Crown):
    def __init__(self, index, distant=False):
        super().__init__("oak", index)
        self.distant = distant

    def branch(self, p, angle, length, rise, bark, leaf):
        # Wider, lower scaffold where the tree has room to spread over a headland.
        # No extra trunks. The second habit retains more open, exposed wood.
        lower = max(0., 1. - p[2] / self.h)
        reach = (1.45, 1.16)[self.index] + .16 * sin(2 * angle + 1.7)
        if leaf is None and (cos(3 * angle) > .12 if self.index == 0 else .3 < lower < .71):
            leaf = np.array([.143, .107, .053])
        super().branch(p, angle, length * reach, rise * .84 - .26 * lower, bark, leaf)

    def shoot(self, a, b, radius, tone):
        # Dormant tips break back closer to the previous year's growth.
        if radius == .012:
            b = a + .67*(b-a)
        super().shoot(a, b, radius, tone)

    def blade(self, a, direction, width, tone):
        # A forked spray. Edge lobes have separate folds and tapered tips.
        # Use position for variation so tip detail never reseeds the skeleton.
        x, y, z = a
        phase = 1.9*x - .82*y + 1.9*sin(z*1.61)
        side = unit(np.array([-direction[1], direction[0], 0.]))
        w = width * (1.21 + .25 * sin(phase + y))
        span = unit(direction) * min(.463, np.linalg.norm(direction) * 1.11)
        bend = .54 * w * sin(phase + x*23.) * Z
        first = len(self.vertices)
        tint = tone * ((.87, 1.12, .78) if self.index == 0 else (1., 1.12, .92))
        tint *= (.95 + .29*sin(phase) + .16*cos(2.2*z + x))
        if self.distant:
            # Same attachment and seed. Keep both lobes and omit small folds.
            self.vertices.extend((a, a + .58*span - 1.22*w*side - .46*w*Z,
                                  a + span + bend, a + .6*span + 1.06*w*side))
            self.paint.extend(tint * k for k in (.37, .88, 1.29, .91))
            self.fronds.extend(range(first, first+4))
            self.triangles.extend(((first, first+1, first+2), (first, first+2, first+3)))
            return
        self.vertices.extend((
            a,
            a + .54*span - .1*w*side + .28*bend,
            a + .5*span - 1.27*w*side - .53*w*Z,
            a + .48*span - .47*w*side + bend,
            a + .95*span - .86*w*side - .21*w*Z,
            a + span + .13*w*side + .34*w*Z + bend,
            a + .56*span + .54*w*side - .32*w*Z,
            a + .69*span + 1.18*w*side + bend,
        ))
        self.paint.extend(tint * k for k in (.37, .91, 1.09, .74, 1.22, 1.31, .83, 1.19))
        self.fronds.extend(range(first, first+8))
        border = (0, 2, 3, 4, 5, 6, 7, 0)
        for u, v in zip(border, border[1:]):
            self.triangles.append((first+1, first+u, first+v))


def folded(arrays):
    """Keep grain and topology. Splay the low branches and settle the upper ones."""
    v, f, c = arrays
    v = v.copy()
    x, y, z = v.T
    h = z.max()
    crown = np.clip(z / (.34 * h), 0, 1)
    floor = .05*h - .05
    depth = np.maximum(x + .026*h*crown - floor + .43, 0.)
    high = np.maximum(-x - .45, 0.)
    y += np.tanh(2.5*y) * (.37*depth + .16*high)
    x += .026*h*crown - depth + .43*depth/np.hypot(.43, depth)
    x += high - 2.29*np.tanh(high / 2.29)
    return v, f, c


def oaks():
    for index, far in ((0, False), (1, False), (0, True), (1, True)):
        oak = Oak(index, far)
        arrays = oak.build()
        mask = np.zeros(len(arrays[0]), bool)
        mask[oak.fronds] = True
        name = "SM_tree_oak_" + str(index) + ("_far" if far else "")
        yield name, "Bough", arrays, mask
        yield name + "_down", "Bough", folded(arrays), mask


def supports():
    """One underside sample per 20 cm patch. Include both detail levels."""
    points = {}
    for name, _, (v, _, _), _ in oaks():
        if not name.endswith("_down"):
            continue
        key = name.replace("_far", "").removesuffix("_down")
        surface = points.setdefault(key, {})
        for x, y, z in v:
            bin_id = int(y//.2), int(z//.2)
            if bin_id not in surface or surface[bin_id][0] < x:
                surface[bin_id] = [round(float(k), 5) for k in (x, y, z)]
    return {k: list(v.values()) for k, v in points.items()}


if __name__ == "__main__":
    import json
    folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    export(folder, plants_fn=oaks)
    (folder / "supports.json").write_bytes(json.dumps(supports(), separators=(",", ":")).encode())
