"""Tests for street_debris_plan.py (plain Python): python tools/unreal/test_street_debris_plan.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_debris_plan as plan  # noqa: E402

KERB = [(5.0, 0.0, 5.0, 60.0, 1.0, 0.0, 0.02, "kerb")]


class DebrisPlanTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(plan.pieces(KERB, []), plan.pieces(KERB, []))
        pieces = plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)])
        self.assertEqual(plan.spills(pieces), plan.spills(pieces))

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

    def test_debris_lies_on_the_normals_side(self):
        for p in plan.pieces(KERB, []):
            self.assertGreaterEqual(p["x"], 5.0)

    def test_pile_only_where_dense(self):
        quiet = plan.pieces(KERB, [])
        self.assertFalse(any(p["pile"] for p in quiet))
        self.assertTrue(any(p["pile"] for p in plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)])))

    def test_heap_size_follows_density_and_roll(self):
        self.assertEqual(plan.heap_size(0.9, 0.1), "large")
        self.assertEqual(plan.heap_size(0.9, 0.5), "medium")
        self.assertEqual(plan.heap_size(0.9, 0.9), "small")
        self.assertEqual(plan.heap_size(0.6, 0.1), "medium")   # not dense enough for a large one
        self.assertEqual(plan.heap_size(0.4, 0.0), "small")    # nor for a medium one

    def test_pile_has_a_heap_size_and_a_single_piece_none(self):
        pieces = plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)])
        for p in pieces:
            self.assertEqual(p["pile"], p["heap"] is not None)
            if p["pile"]:
                self.assertGreaterEqual(p["scale"], plan.HEAP_SCALE[0])
                self.assertLessEqual(p["scale"], plan.HEAP_SCALE[1])
        self.assertTrue({p["heap"] for p in pieces} - {None})

    def test_heaps_keep_clear_of_each_other(self):
        heaps = [p for p in plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)]) if p["heap"]]
        self.assertGreater(len(heaps), 1)
        for i, a in enumerate(heaps):
            for b in heaps[i + 1:]:
                radii = plan.HEAP_RADIUS_M[a["heap"]] * a["scale"] + plan.HEAP_RADIUS_M[b["heap"]] * b["scale"]
                self.assertGreaterEqual(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), radii * plan.HEAP_GAP - 1e-9)

    def test_rejecting_a_heap_does_not_move_the_other_pieces(self):
        damage = [(5.0, 30.0, 40.0, 1.0)]
        packed = plan.pieces(KERB, damage)
        old = plan.HEAP_GAP
        plan.HEAP_GAP = 0.0   # no heap is ever too close to another
        self.addCleanup(setattr, plan, "HEAP_GAP", old)
        free = plan.pieces(KERB, damage)
        self.assertEqual(len(packed), len(free))
        self.assertLess(sum(1 for p in packed if p["heap"]), sum(1 for p in free if p["heap"]))   # some were rejected
        for a, b in zip(packed, free):
            self.assertEqual((a["x"], a["y"], a["yaw_deg"], a["u"]), (b["x"], b["y"], b["yaw_deg"], b["u"]))

    def test_spill_lies_only_at_the_toes_of_medium_and_large_heaps(self):
        pieces = plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)])
        heaps = [p for p in pieces if p["heap"]]
        spills = plan.spills(pieces)
        self.assertTrue(spills)
        self.assertEqual(len(spills), sum(plan.SPILL_PER_HEAP.get(p["heap"], 0) for p in heaps))
        self.assertEqual(plan.spills([p for p in pieces if p["heap"] in (None, "small")]), [])
        for s in spills:
            near = [p for p in heaps if p["heap"] in plan.SPILL_PER_HEAP and abs(
                math.hypot(s["x"] - p["x"], s["y"] - p["y"]) - plan.HEAP_RADIUS_M[p["heap"]] * p["scale"] * plan.SPILL_AT) < 1e-6]
            self.assertTrue(near, "a spill that is not on the edge of a medium or large heap")
            self.assertTrue(plan.SPILL_ALONG[0] <= s["along"] <= plan.SPILL_ALONG[1])
            self.assertTrue(plan.SPILL_ACROSS[0] <= s["across"] <= plan.SPILL_ACROSS[1])

    def test_scatter_keeps_clear_of_fixed_heaps_and_lists_them_first(self):
        fixed = [{"x": 7.0, "y": 30.0, "z": 0.0, "kind": "base", "yaw_deg": 0.0, "pitch_deg": 0.0, "roll_deg": 0.0,
                  "scale": 1.0, "pile": True, "heap": "large", "u": 0.5}]
        out = plan.pieces(KERB, [(5.0, 30.0, 40.0, 1.0)], fixed=fixed)
        self.assertEqual(out[:1], fixed)
        for p in out[1:]:
            if p["heap"]:
                radii = plan.HEAP_RADIUS_M["large"] + plan.HEAP_RADIUS_M[p["heap"]] * p["scale"]
                self.assertGreaterEqual(math.hypot(p["x"] - 7.0, p["y"] - 30.0), radii * plan.HEAP_GAP - 1e-9)

    def test_the_piece_cap_counts_the_fixed_pieces(self):
        fixed = [{"x": 7.0, "y": 30.0, "z": 0.0, "kind": "base", "yaw_deg": 0.0, "pitch_deg": 0.0, "roll_deg": 0.0,
                  "scale": 1.0, "pile": True, "heap": "small", "u": 0.5}]
        old = plan.MAX_PIECES
        plan.MAX_PIECES = len(fixed) - 1
        self.addCleanup(setattr, plan, "MAX_PIECES", old)
        with self.assertRaisesRegex(plan.PlanError, "pieces: at most"):
            plan.pieces(KERB, [], fixed=fixed)

    def test_bad_input_is_refused(self):
        for bad in ([(0, 0, 0, 0, 1, 0, 0, "kerb")], [(0, 0, 1, 0, 2, 0, 0, "kerb")],
                    [(0, 0, 1, 0, 1, 0, 0, "moat")], [(0, 0, 1, 0, 1, 0, float("nan"), "kerb")], [(0, 0, 1)]):
            with self.assertRaises(plan.PlanError):
                plan.pieces(bad, [])
        with self.assertRaises(plan.PlanError):
            plan.pieces(KERB, [(0, 0, 0.0, 0.5)])
        with self.assertRaises(plan.PlanError):
            plan.pieces(KERB, [(0, 0, 5.0, 1.5)])

    def test_field_lies_at_its_hosts_offset_turned_with_the_host(self):
        # the round-seven torn corner's bank: 18.4 m along the block and 9.5 m to its street (south) side
        x, y = plan.field_position(-42.0, 78.0, 0.0, 18.4, -9.5)
        self.assertAlmostEqual(x, -23.6)
        self.assertAlmostEqual(y, 68.5)
        x, y = plan.field_position(10.0, 20.0, 90.0, 18.4, -9.5)   # the host turned a quarter anticlockwise
        self.assertAlmostEqual(x, 19.5)
        self.assertAlmostEqual(y, 38.4)
        with self.assertRaises(plan.PlanError):
            plan.field_position(0.0, 0.0, float("nan"), 1.0, 1.0)

    def test_too_many_is_refused(self):
        long_line = [(0.0, 0.0, 0.0, 5000.0, 1.0, 0.0, 0.0, "kerb")]
        with self.assertRaisesRegex(plan.PlanError, "pieces: at most"):
            plan.pieces(long_line, [(0.0, 2500.0, 3000.0, 1.0)])  # valid input, only too many pieces


if __name__ == "__main__":
    unittest.main()
