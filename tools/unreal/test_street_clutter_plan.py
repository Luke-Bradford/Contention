"""Tests for street_clutter_plan.py (plain Python): python tools/unreal/test_street_clutter_plan.py"""
import collections
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_clutter_plan as plan  # noqa: E402

YARD = ("yard", (0.0, 0.0, 100.0, 100.0), 0.0)
KERB = ("kerb", (0.0, 0.0, 2.0, 500.0), 0.02)
ROAD = ("road", (1.0, 0.0, 4.3, 300.0), -0.13)
HIT = [(50.0, 50.0, 200.0, 1.0)]   # damage over the whole yard: every piece is kept


class ClutterPlanTests(unittest.TestCase):
    def test_densities_are_the_kits(self):
        for kind, per_100 in plan.PER_100_M2.items():
            self.assertEqual(sum(plan.COUNTS[kind].values()), per_100, kind)
        self.assertEqual(len(plan.IDS), 16)
        self.assertEqual(plan.counts_for("yard", 10000.0)["clutter_brick_spill"], 4 * 100)
        self.assertEqual(plan.counts_for("kerb", 100.0)["clutter_tyre"], 2)
        self.assertEqual(plan.counts_for("road", 100.0), {i: 1 for i in plan.COUNTS["road"]})

    def test_full_damage_keeps_every_candidate_at_the_report_counts(self):
        out = plan.plan([YARD], [], HIT)
        self.assertEqual(len(out), 26 * 100)
        by_id = collections.Counter(p["id"] for p in out)
        self.assertEqual(by_id, collections.Counter({i: n * 100 for i, n in plan.COUNTS["yard"].items()}))

    def test_undamaged_ground_keeps_only_the_floor_share(self):
        out = plan.plan([YARD], [], [])
        share = len(out) / 2600.0
        self.assertAlmostEqual(share, plan.FLOOR, delta=0.03)

    def test_keep_share_runs_from_the_floor_to_one(self):
        self.assertAlmostEqual(plan.keep_share(0.0, 0.0, []), plan.FLOOR)
        self.assertAlmostEqual(plan.keep_share(50.0, 50.0, HIT), 1.0)
        mid = plan.keep_share(55.0, 50.0, [(50.0, 50.0, 10.0, 0.3)])
        self.assertTrue(plan.FLOOR < mid < 1.0)

    def test_same_inputs_same_plan_and_other_seed_differs(self):
        a, b = plan.plan([YARD, ROAD], [], HIT), plan.plan([YARD, ROAD], [], HIT)
        self.assertEqual(a, b)
        self.assertNotEqual(a, plan.plan([YARD, ROAD], [], HIT, seed=1))

    def test_pieces_lie_in_their_zone_at_its_height_and_scale_range(self):
        for zone in (YARD, KERB, ROAD):
            x0, y0, x1, y1 = zone[1]
            out = plan.plan([zone], [], [(x0, y0, 1000.0, 1.0)])
            self.assertTrue(out)
            for p in out:
                self.assertTrue(x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1, p)
                self.assertEqual((p["kind"], p["z"]), (zone[0], zone[2]))
                self.assertTrue(plan.SCALE[0] <= p["scale"] <= plan.SCALE[1])
                self.assertTrue(abs(p["tilt_deg"]) <= plan.TILT_DEG and abs(p["pitch_deg"]) <= plan.TILT_DEG)

    def test_kerb_pieces_lie_along_the_street(self):
        for p in plan.plan([KERB], [], [(1.0, 250.0, 1000.0, 1.0)]):
            off = min(abs((p["yaw_deg"] - base + 180.0) % 360.0 - 180.0) for base in (90.0, 270.0))
            self.assertLessEqual(off, plan.KERB_ALIGN_DEG + 1e-9, p)

    def test_keep_outs_and_avoid_circles_are_clear(self):
        keep = [(20.0, 20.0, 40.0, 60.0)]
        avoid = [(70.0, 70.0, 10.0)]
        out = plan.plan([YARD], keep, HIT, avoid)
        self.assertTrue(out)
        for p in out:
            self.assertFalse(20.0 <= p["x"] <= 40.0 and 20.0 <= p["y"] <= 60.0)
            self.assertGreaterEqual(math.hypot(p["x"] - 70.0, p["y"] - 70.0), 10.0)
        self.assertLess(len(out), 2600)

    def test_a_rejected_candidate_moves_no_other_piece(self):
        free = {(p["id"], round(p["x"], 9), round(p["y"], 9)) for p in plan.plan([YARD], [], HIT)}
        blocked = plan.plan([YARD], [(20.0, 20.0, 40.0, 60.0)], HIT)
        self.assertTrue(all((p["id"], round(p["x"], 9), round(p["y"], 9)) in free for p in blocked))

    def test_bad_inputs_stop_the_plan(self):
        bad = [([("sea", (0, 0, 1, 1), 0.0)], [], []), ([("yard", (1, 0, 0, 1), 0.0)], [], []),
               ([("yard", (0, 0, 1, float("nan")), 0.0)], [], []), ([YARD], [(0, 0, 1)], []),
               ([YARD], [], [(0, 0, 0.0, 0.5)]), ([YARD], [], [(0, 0, 5.0)])]
        for zones, keep, damage in bad:
            with self.assertRaises(plan.PlanError, msg=repr((zones, keep, damage))):
                plan.plan(zones, keep, damage)
        with self.assertRaises(plan.PlanError):
            plan.plan([YARD], [], HIT, [(1.0, 1.0, -1.0)])
        with self.assertRaises(plan.PlanError):
            plan.plan([("yard", (0.0, 0.0, 5000.0, 5000.0), 0.0)], [], HIT)   # too many candidates, stopped before drawing any
        with self.assertRaises(plan.PlanError):
            plan.plan([("yard", (0.0, 0.0, 1000.0, 1000.0), 0.0)], [], [(500.0, 500.0, 9e9, 1.0)])


if __name__ == "__main__":
    unittest.main()
