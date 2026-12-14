"""Fast geometry contracts. Run python -m unittest discover -s tools/art/court."""
import math
import unittest

import block


class Survey:
    def __init__(self):
        self.parts = []
        self.frame(0)

    def frame(self, side, offset=0):
        self.side, self.offset = side, offset

    def record(self, kind, mat, points):
        self.parts.append((self.group, self.side, self.offset, kind, mat, points))

    def box(self, mat, x, y, z, xx, yy, zz, bevel=0):
        if min(xx-x, yy-y, zz-z) <= 0:
            raise ValueError(f"reversed {mat} part")
        self.record("box", mat, [(x, y, z), (xx, yy, zz)])

    def rod(self, mat, start, end, radius, sides=8):
        if math.dist(start, end) < .001 or radius <= 0 or sides < 3:
            raise ValueError(f"degenerate {mat} part")
        self.record("rod", mat, [start, end])

    def solid(self, mat, points, thickness):
        if thickness <= 0 or len(set(points)) < 3:
            raise ValueError(f"degenerate {mat} part")
        self.record("sheet", mat, points)


def record(build):
    survey = Survey()
    build(survey)
    return survey.parts


class TestCourt(unittest.TestCase):
    def test_complete_and_repeatable(self):
        parts = record(block.building) + record(block.street)
        self.assertEqual({part[4] for part in parts}, set(block.SURFACES))
        self.assertEqual(parts, record(block.building) + record(block.street))

    def test_roof_plane_and_coverage(self):
        area = 0
        for group, side, offset, kind, mat, points in record(block.building):
            if group != "Roof":
                continue
            self.assertEqual(offset, 0)
            if kind != "sheet" or mat not in ("Zinc", "Tin"):
                continue
            # Ignore raised flashing around skylights.
            if min(z for x, y, z in points) > block.EAVES+.02:
                continue
            for x, y, z in points:
                h = block.roof_z(y, x) if side%2 else block.roof_z(x, y)
                self.assertAlmostEqual(z, h+.016)
            signed = sum(p[0]*q[1]-p[1]*q[0] for p, q in zip(points, points[1:]+points[:1])) / 2
            self.assertGreater(signed, 0)
            area += signed
        self.assertAlmostEqual(area, (block.WIDTH+2*block.OVERHANG)*(block.DEPTH+2*block.OVERHANG))

    def test_street_and_back_have_six_decks_each(self):
        parts = record(block.building)
        for side in (0, 2):
            decks = [p for g, s, _, k, m, p in parts
                     if s == side and k == "box" and m == "Stone" and p[0][1] == -1.18]
            self.assertEqual(sorted(round(p[1][2], 2) for p in decks), [3.72, 3.72, 6.72, 6.72, 9.72, 9.72])
            for a, b in decks:
                self.assertAlmostEqual(abs((a[0]+b[0])/2), 6)

    def test_entrance_and_sashes(self):
        parts = record(block.building)
        for side in (0, 2):
            boxes = [(m, p) for g, s, _, k, m, p in parts if g == "Level_1" and s == side and k == "box"]
            leaves = [p for m, p in boxes if m == "Petrol" and p[0][2] == block.GROUND]
            self.assertEqual(len(leaves), 2)
            landing = next(p for m, p in boxes if m == "Stone" and p[0][1] == -1.23)
            self.assertEqual(landing[1][2], block.GROUND)
            panes = [p for m, p in boxes if m in ("Pane", "Smoke") and p[0][2] == block.GROUND+.77]
            self.assertEqual(len(panes), 6)
            for a, b in panes:
                self.assertGreater(a[1], .15)
                self.assertLess(b[1], .29)
