"""West lane canopy, terrain margins and grade-relative fall checks."""

import json
from math import cos, sin, tan
from pathlib import Path
import unittest

import numpy as np

from thicket_ground import Headland, grass, margin
from thicket_mesh import oaks, supports
from thicket_seat import seat


def row(x):
    return {"xy": [x, 800], "yaw": 0., "radius": 1.46, "height": 2.}


class Ground:
    def node(self, i, j):
        return 0, int(j > 8*801), 0, 0


class Edges(unittest.TestCase):
    def test_hedge_flanks_stop_at_missing_section(self):
        parts = [row(x) for x in (350, 352, 358, 360)]
        survey = Headland(parts, [], [])
        self.assertEqual(survey(355., 800.)[0], 0)
        self.assertGreater(survey(351., 802.)[0], .46)
        self.assertEqual(survey(351., 806.)[0], 0)
        self.assertEqual(survey(351., 799.), Headland(reversed(parts), [], [])(351., 799.))
        part = row(352)
        part["yaw"] = 1.570796
        self.assertGreater(Headland([part], [], [])(355., 800.)[0], .4)

    def test_lost_section_does_not_reseed_adjacent_growth(self):
        a, b = row(350), row(360)
        shots = list(margin([a, b], [], [], Ground()))
        self.assertEqual(shots, list(margin([a], [], [], Ground())) + list(margin([b], [], [], Ground())))
        self.assertGreater(len(shots), 6)
        for key, _, x, y, _, w, h in shots:
            self.assertLessEqual(round(8*y), 8*801)
            self.assertGreater(min(w, h), 0)
            if key in ("Thorn", "Briar"):
                self.assertGreater(abs(x - 355.), 4.)

    def test_grass_keeps_positions_and_harvest_litter(self):
        rows = [(3., 325.+x*.1, 790., 1.2, .8, .72) for x in range(225)]
        fresh = list(grass(rows))
        self.assertEqual(list(grass(reversed(rows))), fresh[::-1])
        self.assertEqual({p[0] for p in fresh}, {1, 3})
        self.assertLess(min(p[5] for p in fresh), .3)
        self.assertGreater(max(p[5] for p in fresh), .8)
        for old, new in zip(rows, fresh, strict=True):
            self.assertEqual(old[1:4], new[1:4])
        litter = [(k, 331., 790., 1., .7, .4) for k in range(4, 8)]
        self.assertEqual(list(grass(litter)), litter)

    def test_unreachable_slope(self):
        for points in ([], [[0., 0., 12.]]):
            with self.assertRaisesRegex(ValueError, "slope"):
                seat(points, lambda x, y: -y*2., 0, 0, 15.4, 1., 12.)


class Oaks(unittest.TestCase):
    def test_mesh_pairs_and_grade(self):
        rows = json.loads(Path(__file__).with_name("thicket_release.json").read_bytes())["meshes"]
        samples = supports()
        before = {}
        shapes = set()

        def slope(x, y):
            return .02*x - .057*y

        for name, _, (v, f, c), mask in oaks():
            shapes.add(name)
            self.assertEqual(rows[name], [len(f), int(mask[f[:, 0]].sum())])
            self.assertTrue((mask[f] == mask[f[:, :1]]).all())
            self.assertTrue(np.isfinite(v).all())
            self.assertTrue((c > 0.).all())
            key = name.removesuffix("_down")
            base = key.removesuffix("_far")
            if key != base:
                self.assertLess(len(f), .5*rows[base][0])
            if not name.endswith("_down"):
                before[name] = v, f, c, mask
                continue
            src, triangles, palette, leaves = before[key]
            for old, new in ((src[:, 2], v[:, 2]), (triangles, f), (palette, c), (leaves, mask)):
                np.testing.assert_array_equal(old, new)
            h = v[:, 2].max()
            pivot, tilt = seat(samples[base], slope, 0., 0., h, 1., 12.)
            depth, side, z = v.T
            reach = z * 12. / h
            ground = slope(-side, -reach-depth*sin(tilt))
            clearance = pivot - depth*cos(tilt) + reach*tan(tilt) - ground
            self.assertLess(abs(clearance.min()), .025)
            self.assertLess(clearance.max(), 4.5)
        self.assertEqual(shapes, set(rows))
        installed = json.loads(Path(__file__).with_name("thicket_install.json").read_bytes())
        self.assertEqual(set(installed), {f"Install/Content/Bench/Court/Headland/{name}.uasset" for name in shapes})
