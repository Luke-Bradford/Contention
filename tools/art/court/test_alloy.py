from collections import Counter
from itertools import pairwise
import json
from pathlib import Path
import unittest

from alloy_grade import EAST, Grade, NORTH, PARK, RATE, SOUTH, WEST, belt, fringe
from alloy_inputs import inputs, SCANS
from alloy_lane import section

ROOT = Path(__file__).resolve().parents[3]


class Terrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT / "data/maps/brodek_vale/map.json").read_bytes())
        lane, = (k for k in plan["terrain"] if k["id"] == "west_lane" and k["class"] == "track")
        cls.surface = section(lane["line"])
        cls.grade = Grade(cls.surface.tobytes(), lambda x, y: .07 * x - .035 * y)

    def test_release_and_extent(self):
        with self.assertRaises(ValueError):
            Grade(self.grade.raw[:-1], self.grade.z)
        with self.assertRaises(ValueError):
            Grade(b"?" + self.grade.raw[1:], self.grade.z)
        for edge in [self.surface[0], self.surface[-1], self.surface[:, 0], self.surface[:, -1]]:
            self.assertTrue((edge == (128, 0, 0, 0)).all())
        self.assertLessEqual(len(self.grade.cells), 290)
        self.assertEqual(self.grade.height(370., 820.), self.grade.z(370., 820.))

    def test_contact(self):
        # Four cross-sections. Crown between the wheels, bare ground in each cut.
        for x, centre in [(362, 786.17), (370, 788.11), (376, 789.44), (396, 794.04)]:
            for side in (-1, 1):
                wheels = [self.grade.node(x * RATE, round((centre + side * i / RATE) * RATE))
                          for i in range(5, 10)]
                self.assertLess(min(h for h, *_ in wheels), -15)
                self.assertTrue(all(crown == 0 for depth, _, crown, _ in wheels if depth < -15))
        for cell in self.grade.cells:
            for tri in self.grade.tiles(*cell):
                # The centre of every triangle sits on the rendered plane.
                x, y = [sum(row) / (3 * RATE) for row in zip(*tri)]
                height = sum(self.grade.z(i / RATE, j / RATE) + .001 * self.grade.node(i, j)[0]
                             for i, j in tri) / 3
                self.assertAlmostEqual(height, self.grade.height(x, y), places=7)

    def test_parked_belts(self):
        from math import cos, sin
        x, y, a = PARK
        for side in (-1, 1):
            self.assertEqual(belt(x - side*1.49*sin(a), y + side*1.49*cos(a)), 1.)
            self.assertEqual(belt(x - side*2.*sin(a), y + side*2.*cos(a)), 0.)
            self.assertEqual(belt(x + 4.*side*cos(a), y + 4.*side*sin(a)), 0.)
        self.assertEqual(belt(x, y), 0.)

    def test_verge(self):
        stems = list(fringe(self.grade))
        self.assertEqual(stems, list(fringe(self.grade)))
        self.assertTrue(300 <= len(stems) <= 550)
        for _, x, y, *rest in stems:
            height, apron, crown, lip = self.grade.node(round(x * RATE), round(y * RATE))
            self.assertTrue(height > 0 and (crown >= 85 or (apron <= 30 and lip >= 77)))
            self.assertTrue(abs(x - 376) >= 4.2 or abs(y - 789.45) >= 3.1)

    def test_stitches(self):
        g = self.grade
        edges = Counter()
        for y in range(SOUTH - 2, NORTH + 2, 2):
            for x in range(WEST - 2, EAST + 2, 2):
                for a, b, c in g.tiles(x, y):
                    self.assertGreater((b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0]), 0)
                    edges.update(pairwise((a, b, c, a)))
        for (a, b), n in edges.items():
            self.assertEqual(n, 1)
            if a[0] == b[0] and a[0] in ((WEST-2)*RATE, (EAST+2)*RATE):
                continue
            if a[1] == b[1] and a[1] in ((SOUTH-2)*RATE, (NORTH+2)*RATE):
                continue
            self.assertEqual(edges[b, a], 1)


class Scans(unittest.TestCase):
    def test_inputs(self):
        rows = [(texture, 1. / scale, key) for (texture, scale), key in SCANS.items()]
        self.assertEqual(inputs(reversed(rows)), {k: k for k in SCANS.values()})
        for bad in [rows[:-1], rows + rows, [("other", rows[0][1], 0)] + rows[1:]]:
            with self.assertRaises(ValueError):
                inputs(bad)
