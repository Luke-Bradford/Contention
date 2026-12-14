"""Tests for foot_rules.py (#861): the ankle measures the soldier clip check reports."""
import math
import unittest

import foot_rules as fr
import pose_math as pm


def qaxis(axis, deg):
    a = pm.norm(axis)
    h = math.radians(deg) * 0.5
    return (a[0] * math.sin(h), a[1] * math.sin(h), a[2] * math.sin(h), math.cos(h))


IDENTITY = (0.0, 0.0, 0.0, 1.0)
# A standing leg, mannequin space (+Y forward, +X left, +Z up): knee over the ankle, the ball ahead and below it.
KNEE, ANKLE, BALL = (10.0, 2.0, 50.0), (10.0, -2.0, 9.0), (10.0, 12.0, 3.0)
HINGE = pm.hinge_axis(KNEE, ANKLE, BALL)


class FlexTest(unittest.TestCase):
    def test_standing_foot(self):
        self.assertAlmostEqual(pm.flex_deg(KNEE, ANKLE, BALL), 72.4, places=1)  # acos(190 / (41.19 * 15.23))

    def test_in_line_is_zero_and_folded_back_is_180(self):
        self.assertAlmostEqual(pm.flex_deg((0, 0, 10), (0, 0, 0), (0, 0, -5)), 0.0)
        self.assertAlmostEqual(pm.flex_deg((0, 0, 10), (0, 0, 0), (0, 0, 5)), 180.0)

    def test_hinge_axis_is_across_the_foot(self):
        # The leg lies in the YZ plane, so the hinge runs along X.
        self.assertAlmostEqual(abs(HINGE[0]), 1.0, places=6)


class SwingTwistTest(unittest.TestCase):
    def test_pure_twist(self):
        twist, swing = fr.swing_twist(qaxis((1, 0, 0), 40.0), (1, 0, 0))
        self.assertAlmostEqual(twist, 40.0, places=4)
        self.assertAlmostEqual(swing, 0.0, places=4)

    def test_pure_swing(self):
        twist, swing = fr.swing_twist(qaxis((0, 1, 0), 30.0), (1, 0, 0))
        self.assertAlmostEqual(twist, 0.0, places=4)
        self.assertAlmostEqual(swing, 30.0, places=4)

    def test_half_turn_square_to_the_axis(self):
        self.assertEqual(fr.swing_twist((0.0, 1.0, 0.0, 0.0), (1, 0, 0)), (0.0, 180.0))


class OffHingeTest(unittest.TestCase):
    def test_reference_pose_is_zero(self):
        self.assertAlmostEqual(fr.off_hinge_deg(IDENTITY, IDENTITY, IDENTITY, IDENTITY, HINGE), 0.0, places=4)

    def test_bending_about_the_hinge_is_not_off_it(self):
        foot = qaxis(HINGE, 35.0)
        self.assertAlmostEqual(fr.off_hinge_deg(IDENTITY, foot, IDENTITY, IDENTITY, HINGE), 0.0, places=4)

    def test_rolling_the_foot_onto_its_side_is(self):
        foot = qaxis((0, 1, 0), 50.0)  # about the foot's length: rolled onto its outer edge
        self.assertAlmostEqual(fr.off_hinge_deg(IDENTITY, foot, IDENTITY, IDENTITY, HINGE), 50.0, places=4)

    def test_turning_the_whole_leg_changes_nothing(self):
        # Calf and foot turned together (a man lying down): the ankle itself has not moved.
        leg = qaxis((1, 2, 0.5), 75.0)
        self.assertAlmostEqual(fr.off_hinge_deg(leg, leg, IDENTITY, IDENTITY, HINGE), 0.0, places=4)

    def test_measured_from_the_reference_pose_not_from_identity(self):
        # A skeleton whose foot bone rests turned 90 degrees in the calf (bone axes differ between rigs) reads zero at rest.
        rest = qaxis((0, 0, 1), 90.0)
        self.assertAlmostEqual(fr.off_hinge_deg(IDENTITY, rest, IDENTITY, rest, HINGE), 0.0, places=4)


class JudgeTest(unittest.TestCase):
    def test_whole_ankle(self):
        self.assertEqual(fr.judge(75.0, 10.0), [])

    def test_each_fault(self):
        self.assertEqual(fr.judge(fr.FLEX_MIN - 1, 0.0), ["toes_past_pointed"])
        self.assertEqual(fr.judge(fr.FLEX_MAX + 1, 0.0), ["shin_past_bent"])
        self.assertEqual(fr.judge(75.0, fr.OFF_HINGE_MAX + 1), ["off_hinge"])


if __name__ == "__main__":
    unittest.main()
