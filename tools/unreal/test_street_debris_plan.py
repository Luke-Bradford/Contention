"""Tests for street_debris_plan.py (plain Python): python tools/unreal/test_street_debris_plan.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_debris_plan as plan  # noqa: E402

KERB = [(5.0, 0.0, 5.0, 60.0, 1.0, 0.0, 0.02, "kerb")]


class DebrisPlanTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(plan.strips(KERB, []), plan.strips(KERB, []))
        self.assertEqual(plan.pieces(KERB, []), plan.pieces(KERB, []))

    def test_density_rises_near_damage_and_is_capped(self):
        far = plan.density(5.0, 0.0, 0.35, [(5.0, 50.0, 8.0, 0.5)])
        near = plan.density(5.0, 50.0, 0.35, [(5.0, 50.0, 8.0, 0.5)])
        self.assertAlmostEqual(far, 0.35)
        self.assertGreater(near, far)
        self.assertEqual(plan.density(5.0, 50.0, 0.9, [(5.0, 50.0, 8.0, 1.0)]), 1.0)

    def test_more_pieces_and_wider_strips_beside_damage(self):
        damage = [(5.0, 50.0, 8.0, 0.6)]
        hit = [p for p in plan.pieces(KERB, damage) if abs(p["y"] - 50.0) < 8.0]
        quiet = [p for p in plan.pieces(KERB, []) if abs(p["y"] - 50.0) < 8.0]
        self.assertGreater(len(hit), len(quiet))
        wide = max(s["width"] for s in plan.strips(KERB, damage))
        self.assertGreater(wide, max(s["width"] for s in plan.strips(KERB, [])))

    def test_debris_lies_on_the_normals_side(self):
        for s in plan.strips(KERB, []):
            self.assertGreater(s["x"], 5.0)
        for p in plan.pieces(KERB, []):
            self.assertGreaterEqual(p["x"], 5.0)

    def test_pile_only_where_dense(self):
        quiet = plan.pieces(KERB, [])
        self.assertFalse(any(p["pile"] for p in quiet))
        self.assertTrue(any(p["pile"] for p in plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)])))

    def test_bad_input_is_refused(self):
        for bad in ([(0, 0, 0, 0, 1, 0, 0, "kerb")], [(0, 0, 1, 0, 2, 0, 0, "kerb")],
                    [(0, 0, 1, 0, 1, 0, 0, "moat")], [(0, 0, 1, 0, 1, 0, float("nan"), "kerb")], [(0, 0, 1)]):
            with self.assertRaises(plan.PlanError):
                plan.strips(bad, [])
        with self.assertRaises(plan.PlanError):
            plan.strips(KERB, [(0, 0, 0.0, 0.5)])
        with self.assertRaises(plan.PlanError):
            plan.strips(KERB, [(0, 0, 5.0, 1.5)])

    def test_too_many_is_refused(self):
        long_line = [(0.0, 0.0, 0.0, 5000.0, 1.0, 0.0, 0.0, "kerb")]
        with self.assertRaisesRegex(plan.PlanError, "decal strips: at most"):
            plan.strips(long_line, [])
        with self.assertRaisesRegex(plan.PlanError, "pieces: at most"):
            plan.pieces(long_line, [(0.0, 2500.0, 3000.0, 1.0)])  # valid input, only too many pieces


if __name__ == "__main__":
    unittest.main()
