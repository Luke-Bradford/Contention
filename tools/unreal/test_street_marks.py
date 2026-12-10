"""Tests for street_marks.py: where the yard ground is dark, churned, sooty or littered, and the checks on its inputs.

  python -m unittest discover -s tools/unreal -v
"""
import unittest

import street_marks
from street_marks import MarksError

FOOT = [(-48.0, 71.0, -36.0, 85.0)]
CRATER = [(-20.0, 50.0, 2.0)]
DAMAGE = [(-22.0, 64.0, 14.0, 0.5)]


def at(x, y, fp=(), cr=(), dm=(), trees=()):
    return street_marks.marks(x, y, *street_marks.check(fp, cr, dm, trees))


class FeetTest(unittest.TestCase):
    def test_ground_at_a_buildings_foot_is_dark_and_bare(self):
        foot, churn, _s, _l = at(-42.0, 70.5, FOOT)   # 0.5 m south of the wall
        self.assertGreater(foot, 0.9)
        self.assertGreater(churn, 0.7)

    def test_it_fades_to_nothing_with_distance(self):
        near, far = at(-42.0, 69.0, FOOT)[0], at(-42.0, 60.0, FOOT)[0]
        self.assertGreater(near, 0.3)
        self.assertLess(near, 1.0)
        self.assertEqual(far, 0.0)
        self.assertEqual(at(-42.0, 60.0, FOOT)[1], 0.0)

    def test_nothing_without_a_footprint(self):
        self.assertEqual(at(-42.0, 70.5), (0.0, 0.0, 0.0, 0.0))


class CraterTest(unittest.TestCase):
    def test_a_crater_is_churned_inside_and_damp_round_its_rim(self):
        foot, churn, _s, _l = at(-20.0, 50.0, cr=CRATER)
        self.assertEqual((foot, churn), (1.0, 1.0))
        rim_foot, rim_churn, _s, _l = at(-20.0 + 2.0 * 1.5, 50.0, cr=CRATER)   # 1.5 radii out
        self.assertGreater(rim_foot, 0.1)
        self.assertEqual(rim_churn, 0.0)

    def test_far_from_a_crater_is_untouched(self):
        self.assertEqual(at(-10.0, 50.0, cr=CRATER), (0.0, 0.0, 0.0, 0.0))


class SootTest(unittest.TestCase):
    def test_soot_is_heaviest_at_the_damage_and_gone_at_its_radius(self):
        centre, mid, edge = (at(-22.0 + dx, 64.0, dm=DAMAGE)[2] for dx in (0.0, 7.0, 14.0))
        self.assertAlmostEqual(centre, 0.5 * street_marks.SOOT_MAX)
        self.assertTrue(centre > mid > edge)
        self.assertEqual(edge, 0.0)

    def test_heavier_damage_leaves_more(self):
        light, heavy = (at(0.0, 0.0, dm=[(0.0, 0.0, 10.0, w)])[2] for w in (0.2, 0.9))
        self.assertLess(light, heavy)

    def test_overlapping_damage_adds_but_never_passes_one(self):
        both = at(0.0, 0.0, dm=[(0.0, 0.0, 10.0, 1.0)] * 3)[2]
        self.assertEqual(both, 1.0)


class LitterTest(unittest.TestCase):
    def test_litter_lies_under_a_tree_and_not_beyond_its_disc(self):
        self.assertEqual(at(10.0, 10.0, trees=[(10.0, 10.0)])[3], 1.0)
        self.assertEqual(at(10.0 + 5.0, 10.0, trees=[(10.0, 10.0)])[3], 0.0)

    def test_trees_in_a_clump_share_one_disc(self):
        discs = street_marks.merge_trees([(0.0, 0.0), (1.0, 1.0), (2.0, -1.0), (20.0, 0.0)])
        self.assertEqual(discs, [(0.0, 0.0, street_marks.TREE_RADIUS_M), (20.0, 0.0, street_marks.TREE_RADIUS_M)])


class HlslTest(unittest.TestCase):
    def test_every_position_is_written_out_once(self):
        code = street_marks.hlsl(*street_marks.check(FOOT, CRATER, DAMAGE, [(10.0, 10.0)]))
        self.assertEqual(code.count("float2 q = abs"), 1)
        self.assertEqual(code.count("float2(-20.000, 50.000)"), 1)    # the crater
        self.assertEqual(code.count("float2(-22.000, 64.000)"), 1)    # the damage
        self.assertEqual(code.count("float2(10.000, 10.000)"), 1)     # the tree
        self.assertTrue(code.rstrip().endswith("return float4(foot, churn, saturate(soot), litter);"))

    def test_the_constants_are_the_ones_marks_uses(self):
        code = street_marks.hlsl(*street_marks.check(FOOT, [], DAMAGE, []))
        self.assertIn(f"smoothstep({street_marks.FOOT_M[0]:.3f}, {street_marks.FOOT_M[1]:.3f}, d)", code)
        self.assertIn(f"{0.5 * street_marks.SOOT_MAX:.4f}", code)


class CheckTest(unittest.TestCase):
    def test_bad_inputs_are_refused(self):
        bad = [
            ([(1.0, 1.0, 1.0, 5.0)], [], [], []),                   # no area
            ([], [(0.0, 0.0, 0.0)], [], []),                        # radius 0
            ([], [], [(0.0, 0.0, 5.0, 1.5)], []),                   # weight past 1
            ([], [], [(0.0, 0.0, 5.0, 0.0)], []),                   # weight 0
            ([], [(float("nan"), 0.0, 2.0)], [], []),
            ([], [], [], [(1.0,)]),
            ([], [], [], [(1e6, 0.0)]),
        ]
        for args in bad:
            with self.assertRaises(MarksError, msg=repr(args)):
                street_marks.check(*args)

    def test_too_many_is_refused(self):
        with self.assertRaisesRegex(MarksError, "too many"):
            street_marks.check([], [(float(i), 0.0, 1.0) for i in range(street_marks.MAX_CRATERS + 1)], [], [])
        with self.assertRaisesRegex(MarksError, "tree discs"):
            street_marks.check([], [], [], [(10.0 * i, 0.0) for i in range(street_marks.MAX_TREES + 1)])


if __name__ == "__main__":
    unittest.main()
