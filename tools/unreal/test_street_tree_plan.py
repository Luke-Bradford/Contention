"""Tests for street_tree_plan.py (plain Python): python tools/unreal/test_street_tree_plan.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_tree_plan as tp  # noqa: E402

SITES = [("row", float(i), 0.0) for i in range(200)] + [("clump", float(i), 50.0) for i in range(200)]
DAMAGE = [(-22.0, 64.0, 14.0, 0.45), (-8.2, 37.0, 9.0, 0.6), (1.5, 33.0, 7.0, 0.5), (0.5, 93.0, 7.0, 0.5)]


class TreePlanTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(tp.plan(SITES, [(1.0, 2.0)]), tp.plan(SITES, [(1.0, 2.0)]))

    def test_every_site_gets_a_tree_in_order(self):
        out = tp.plan(SITES, [(1.0, 2.0)])
        self.assertEqual(len(out), len(SITES) + 1)
        for (_k, x, y), tree in zip(SITES, out):
            self.assertEqual((tree[1], tree[2]), (x, y))
        self.assertEqual(out[-1][0], tp.SNAG)

    def test_rows_never_get_maples_or_snags_and_clumps_mix_ages(self):
        out = tp.plan(SITES)
        rows = {t[0] for t in out[:200]}
        clumps = {t[0] for t in out[200:]}
        self.assertTrue(rows <= {"winter_poplar", "winter_poplar_young", "winter_pollard"})
        self.assertIn("winter_maple", clumps)
        self.assertIn("winter_maple_young", clumps)
        self.assertNotIn(tp.SNAG, rows | clumps)
        self.assertEqual(len(rows), 3)

    def test_scales_and_yaws_stay_in_range(self):
        out = tp.plan(SITES, [(0.0, 0.0)])
        for tree, (kind, *_rest) in zip(out, SITES):
            self.assertTrue(tp.SCALE[kind][0] <= tree[3] <= tp.SCALE[kind][1])
        for _variant, _x, _y, _scale, yaw in out:
            self.assertTrue(0.0 <= yaw < 360.0)
        self.assertTrue(tp.SCALE["snag"][0] <= out[-1][3] <= tp.SCALE["snag"][1])

    def test_pick_edges(self):
        self.assertEqual(tp.pick(tp.ROW_MIX, 0.0), "winter_poplar")
        self.assertEqual(tp.pick(tp.ROW_MIX, 0.999999), "winter_pollard")

    def test_bad_kind_is_refused(self):
        with self.assertRaises(tp.TreePlanError):
            tp.plan([("hedge", 0.0, 0.0)])

    def test_snags_stand_a_ring_away_clear_and_apart(self):
        snags = tp.snag_sites(DAMAGE, [], lambda x, y: True)
        self.assertEqual(len(snags), tp.SNAG_ZONES)
        for (sx, sy), (x, y, _r, _w) in zip(snags, [DAMAGE[1], DAMAGE[2], DAMAGE[3]]):
            self.assertTrue(tp.SNAG_RING[0] - 1e-9 <= math.hypot(sx - x, sy - y) <= tp.SNAG_RING[1] + 1e-9)
        for i, a in enumerate(snags):
            for b in snags[i + 1:]:
                self.assertGreaterEqual(math.hypot(a[0] - b[0], a[1] - b[1]), tp.SNAG_GAP)

    def test_snag_respects_clear_and_other_trees(self):
        self.assertEqual(tp.snag_sites(DAMAGE, [], lambda x, y: False), [])
        near = [(-8.2 + 9.0, 37.0)]
        for s in tp.snag_sites(DAMAGE, near, lambda x, y: True):
            self.assertGreaterEqual(math.hypot(s[0] - near[0][0], s[1] - near[0][1]), tp.SNAG_GAP)


if __name__ == "__main__":
    unittest.main()
