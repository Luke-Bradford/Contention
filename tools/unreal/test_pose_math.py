"""Tests for pose_math.py (#861): the leg edits that keep the soldiers' ankles on their hinge."""
import unittest

import pose_math as pm

# A kneeling back leg, mannequin space (+Y forward, +X left, +Z up, cm): knee on the ground, the shin running back level.
KNEE, ANKLE = (-15.0, 2.0, 6.0), (-15.0, -40.0, 12.0)


def close(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def turned_ball(q, ankle, ball):
    return pm.add(ankle, pm.qrot(q, pm.sub(ball, ankle)))


class QuaternionTest(unittest.TestCase):
    def test_qbetween_takes_u_to_v(self):
        for u, v in (((1, 0, 0), (0, 1, 0)), ((0, 0, 1), (0.3, -0.2, 0.9)), ((1, 0, 0), (-1, 0, 0))):
            self.assertTrue(close(pm.qrot(pm.qbetween(u, v), pm.norm(u)), pm.norm(v), 1e-9))

    def test_qaxis_turns_about_the_axis(self):
        self.assertTrue(close(pm.qrot(pm.qaxis(pm.Z, 90.0), pm.X), pm.Y, 1e-9))

    def test_slerp_ends_and_middle(self):
        a, b = pm.qaxis(pm.Z, 0.0), pm.qaxis(pm.Z, 90.0)
        self.assertTrue(close(pm.slerp(a, b, 0.0), a, 1e-9))
        self.assertTrue(close(pm.slerp(a, b, 1.0), b, 1e-9))
        self.assertAlmostEqual(pm.qangle(pm.slerp(a, b, 0.5)), 45.0, places=6)


class PitchTurnTest(unittest.TestCase):
    def test_turns_only_about_the_hinge(self):
        # The back foot of the kneel: a ball rolled out to the side is brought round on the hinge, never rolled further.
        ball = (-5.0, -45.0, 4.0)
        hinge = pm.hinge_axis(KNEE, ANKLE, ball)
        q = pm.pitch_turn(KNEE, ANKLE, ball, (0.0, -0.45, -1.0))
        self.assertIsNotNone(q)
        new_ball = turned_ball(q, ANKLE, ball)
        # The rotation axis is the hinge: the hinge of the new pose is the same axis.
        self.assertTrue(close(pm.hinge_axis(KNEE, ANKLE, new_ball), hinge, 1e-6))
        # The ball keeps its distance from the ankle.
        self.assertAlmostEqual(pm.length(pm.sub(new_ball, ANKLE)), pm.length(pm.sub(ball, ANKLE)), places=6)

    def test_reaches_a_target_in_the_legs_plane(self):
        ball = (-15.0, -40.0 + 4.0, 12.0 - 12.0)  # foot down and a little ahead of the ankle
        toward = (0.0, -0.45, -1.0)
        new_ball = turned_ball(pm.pitch_turn(KNEE, ANKLE, ball, toward), ANKLE, ball)
        self.assertLess(pm.angle_deg(pm.sub(new_ball, ANKLE), toward), 1e-4)

    def test_undefined_hinge_or_target(self):
        in_line = pm.add(ANKLE, pm.sub(ANKLE, KNEE))  # foot straight on from the shin: no hinge
        self.assertIsNone(pm.pitch_turn(KNEE, ANKLE, in_line, (0.0, 0.0, -1.0)))
        ball = (-15.0, -36.0, 0.0)
        hinge = pm.hinge_axis(KNEE, ANKLE, ball)
        self.assertIsNone(pm.pitch_turn(KNEE, ANKLE, ball, hinge))  # a target along the hinge has no direction left


class HeelLiftTest(unittest.TestCase):
    # A crouched leg: shin leaning far forward over a flat foot (flex well past 117).
    KNEE, ANKLE, BALL = (0.0, 30.0, 20.0), (0.0, 0.0, 8.0), (0.0, 13.0, 1.0)

    def test_inside_the_limit_is_left_alone(self):
        flex = pm.flex_deg(self.KNEE, self.ANKLE, self.BALL)
        self.assertIsNone(pm.heel_lift(self.KNEE, self.ANKLE, self.BALL, flex + 1.0))

    def test_takes_the_excess_out_about_the_ball(self):
        flex = pm.flex_deg(self.KNEE, self.ANKLE, self.BALL)
        self.assertGreater(flex, 125.0)
        q, ankle = pm.heel_lift(self.KNEE, self.ANKLE, self.BALL, 112.0)
        # The ball stays planted, the heel comes up, the foot keeps its length.
        self.assertGreater(ankle[2], self.ANKLE[2] + 3.0)
        self.assertAlmostEqual(pm.length(pm.sub(self.BALL, ankle)), pm.length(pm.sub(self.BALL, self.ANKLE)), places=6)
        # With the shin moved along with the ankle (as the IK does), the foot's turn leaves it at the limit.
        knee = pm.add(self.KNEE, pm.sub(ankle, self.ANKLE))
        self.assertAlmostEqual(pm.flex_deg(knee, ankle, self.BALL), 112.0, places=4)
        self.assertAlmostEqual(pm.qangle(q), flex - 112.0, places=4)


class LegOutOfGroundTest(unittest.TestCase):
    HIP = (10.0, 0.0, 50.0)

    def test_a_leg_above_the_ground_is_left_alone(self):
        self.assertIsNone(pm.leg_out_of_ground(self.HIP, (10.0, 20.0, 20.0), (10.0, 5.0, 8.0), 7.0, 2.0))

    def test_an_ankle_under_the_ground_comes_up_in_place(self):
        target, pole = pm.leg_out_of_ground(self.HIP, (10.0, 20.0, 20.0), (10.0, -5.0, -30.0), 7.0, 2.0)
        self.assertEqual(target, (10.0, -5.0, 7.0))
        self.assertGreater(pole[2], 0.5)  # the knee is sent up as well as toward where it was
        self.assertGreater(pole[1], 0.0)

    def test_a_knee_under_the_ground_alone_also_counts(self):
        target, _ = pm.leg_out_of_ground(self.HIP, (10.0, 20.0, -4.0), (10.0, -5.0, 9.0), 7.0, 2.0)
        self.assertEqual(target, (10.0, -5.0, 9.0))


if __name__ == "__main__":
    unittest.main()
