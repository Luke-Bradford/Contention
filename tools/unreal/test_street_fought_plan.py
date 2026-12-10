"""Tests for street_fought_plan.py (plain Python): python tools/unreal/test_street_fought_plan.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_fought_plan as plan  # noqa: E402

YARDS = [(-75.0, -55.0, -9.5, 175.0), (9.0, -55.0, 85.0, 175.0)]
KEEP_OUT = [(-67.0, 69.5, -17.0, 86.5), (4.5, 113.0, 80.0, 127.0)]
DAMAGE = [(-24.0, 58.0, 16.0, 0.5), (-22.0, 64.0, 14.0, 0.45), (43.0, 150.0, 14.0, 0.5), (30.0, 60.0, 16.0, 0.35)]
ROADS = [(1.5, 15.0, "crater_asphalt_360"), (-2.0, 72.0, "crater_asphalt_180")]


def inside(p, rects):
    return any(x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1 for x0, y0, x1, y1 in rects)


def near_damage(p):
    return any(math.hypot(p["x"] - x, p["y"] - y) < r for x, y, r, _w in DAMAGE)


class FoughtPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan.plan(YARDS, KEEP_OUT, DAMAGE, ROADS)

    def test_deterministic_and_seeded(self):
        self.assertEqual(self.plan, plan.plan(YARDS, KEEP_OUT, DAMAGE, ROADS))
        self.assertNotEqual(self.plan, plan.plan(YARDS, KEEP_OUT, DAMAGE, ROADS, seed=1))

    def test_everything_is_in_the_yards_and_out_of_the_keep_out(self):
        for kind in ("clusters", "props", "ruts"):
            for p in self.plan[kind]:
                self.assertTrue(inside(p, YARDS), p)
                self.assertFalse(inside(p, KEEP_OUT), p)
        for c in self.plan["craters"]:
            if c["surface"] == "soil":
                self.assertTrue(inside(c, YARDS), c)
                self.assertFalse(inside(c, KEEP_OUT), c)

    def test_road_craters_are_the_given_ones_first(self):
        asphalt = [c for c in self.plan["craters"] if c["surface"] == "asphalt"]
        self.assertEqual([(c["x"], c["y"], c["id"]) for c in asphalt], ROADS)
        self.assertEqual(self.plan["craters"][:2], asphalt)

    def test_craters_keep_clear_of_each_other(self):
        cs = self.plan["craters"]
        for i, a in enumerate(cs):
            for b in cs[i + 1:]:
                gap = plan.CRATER_RADIUS_M[a["id"]] * a["scale"] + plan.CRATER_RADIUS_M[b["id"]] * b["scale"]
                if a["surface"] == b["surface"] == "soil":
                    self.assertGreaterEqual(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), gap, (a, b))

    def test_clutter_lies_mostly_on_damaged_ground(self):
        # The damaged ground is a small part of the yards: most of the props still lie on it.
        near = [p for p in self.plan["props"] if near_damage(p)]
        self.assertGreater(len(near), len(self.plan["props"]) / 2)

    def test_no_damage_means_a_quieter_yard(self):
        quiet = plan.plan(YARDS, KEEP_OUT, [], ROADS)
        self.assertLess(len(quiet["props"]), len(self.plan["props"]))
        self.assertEqual([c["surface"] for c in quiet["craters"]], ["asphalt", "asphalt"])

    def test_counts_and_kit_hold(self):
        self.assertTrue(self.plan["clusters"])
        self.assertTrue({p["id"] for p in self.plan["clusters"]} <= set(plan.CLUSTERS))
        self.assertTrue(0 < len(self.plan["ruts"]) <= plan.RUT_COUNT)
        self.assertGreater(len(self.plan["props"]), plan.PROP_COUNT / 2)
        self.assertLessEqual(len(self.plan["props"]), plan.PROP_COUNT)
        self.assertEqual({p["id"] for p in self.plan["props"]}, set(plan.PROPS))
        self.assertTrue({r["id"] for r in self.plan["ruts"]} <= set(plan.RUTS))

    def test_exact_counts_for_the_test_layout(self):
        # Pinned so a constant cannot change without the PR text that quotes it (the street's own counts are in the PR body).
        self.assertEqual({k: len(v) for k, v in self.plan.items()}, {"craters": 20, "clusters": 3, "props": 110, "ruts": 9})

    def test_whole_crater_lies_in_a_yard(self):
        for c in self.plan["craters"]:
            if c["surface"] == "soil":
                r = plan.CRATER_RADIUS_M[c["id"]] * c["scale"]
                self.assertTrue(plan._within_yard(c["x"], c["y"], r, YARDS), c)

    def test_within_yard_refuses_an_overhang(self):
        self.assertFalse(plan._within_yard(-10.0, 0.0, 4.6, YARDS))
        self.assertTrue(plan._within_yard(-20.0, 0.0, 4.6, YARDS))

    def test_ruts_keep_clear_of_clusters(self):
        for r in self.plan["ruts"]:
            for c in self.plan["clusters"]:
                self.assertGreaterEqual(math.hypot(r["x"] - c["x"], r["y"] - c["y"]), 1.5 + plan.RUT_GAP_M * 0.5 - 1e-9)

    def test_ruts_run_towards_the_road(self):
        for r in self.plan["ruts"]:
            along = abs(math.cos(math.radians(r["yaw_deg"])))
            self.assertGreaterEqual(along, math.cos(math.radians(plan.RUT_YAW_SPREAD_DEG)) - 1e-9, r)

    def test_bad_input_is_refused(self):
        with self.assertRaises(plan.FoughtError):
            plan.plan([], KEEP_OUT, DAMAGE, ROADS)
        with self.assertRaises(plan.FoughtError):
            plan.plan([(5.0, 0.0, 1.0, 9.0)], KEEP_OUT, DAMAGE, ROADS)
        with self.assertRaises(plan.FoughtError):
            plan.plan(YARDS, KEEP_OUT, DAMAGE, [(0.0, 0.0, "crater_soil_150")])
        with self.assertRaises(plan.FoughtError):
            plan.plan(YARDS, KEEP_OUT, [(0.0, 0.0, 0.0, 0.5)], ROADS)
        with self.assertRaises(plan.FoughtError):
            plan.plan(YARDS, [(0.0, 0.0, float("nan"), 1.0)], DAMAGE, ROADS)


if __name__ == "__main__":
    unittest.main()
