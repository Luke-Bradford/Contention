"""Tests of the garden plots (#733). Run: python -m unittest tools/unreal/test_town_edge_plots.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import town_edge_plots as P  # noqa: E402

POLY = [(0.0, 0.0), (120.0, 0.0), (120.0, 90.0), (0.0, 90.0)]
HOUSE = [(40.0, 30.0), (60.0, 30.0), (60.0, 45.0), (40.0, 45.0)]


class Plots(unittest.TestCase):
    def test_plots_lie_inside_the_polygon_and_clear_of_the_keep_out(self):
        ps = P.plots(POLY, 3, [HOUSE])
        self.assertGreater(len(ps), 12)
        for p in ps:
            self.assertTrue(P.inside(p["centre"], POLY))
            self.assertGreaterEqual(sum(P.inside(q, POLY) for q in p["quad"]), 3)       # an edge of the garden may cut one corner
            for q in p["quad"]:
                self.assertFalse(P.inside(q, HOUSE))
            self.assertFalse(P.inside(p["centre"], HOUSE))

    def test_plots_do_not_overlap_and_leave_a_path(self):
        ps = P.plots(POLY, 3, [])
        for i, a in enumerate(ps):
            for b in ps[i + 1:]:
                d = math.dist(a["centre"], b["centre"])
                self.assertGreaterEqual(d, min(P.CELL) - 1e-6)

    def test_same_seed_same_plots_and_the_seed_changes_the_uses(self):
        self.assertEqual(P.plots(POLY, 5), P.plots(POLY, 5))
        self.assertNotEqual([p["use"] for p in P.plots(POLY, 5)], [p["use"] for p in P.plots(POLY, 6)])

    def test_every_plot_has_four_edges_and_a_use(self):
        for p in P.plots(POLY, 1):
            self.assertEqual(len(p["edges"]), 4)
            self.assertIn(p["use"], P.USES)

    def test_sheds_stand_inside_their_plot(self):
        sheds = [p for p in P.plots(POLY, 9) if p["shed"]]
        self.assertGreater(len(sheds), 2)
        for p in sheds:
            self.assertTrue(P.inside(p["shed"][:2], p["quad"]))


if __name__ == "__main__":
    unittest.main()
