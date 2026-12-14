"""Ankle measures for the soldiers' clips (#861: "troops look like they had broken ankles"). Plain Python, no editor:
soldier_foot_check.py feeds it bone positions and rotations read from each clip, tests run in CI (test_foot_rules.py).

An ankle is a hinge with a little play. Two numbers per foot per frame say whether it looks broken:
  flex      the angle between the shin (knee to ankle) and the foot (ankle to ball), degrees. Standing on the
            template mannequin and the soldiers it is about 75 (the foot bone runs down to the ball). Pointing the toes
            (plantar flexion) closes it toward 0, the foot in line with the shin; the shin bent forward over a flat foot
            (dorsiflexion, a deep squat) opens it.
  off_hinge how far the foot is turned, relative to the shin, other than about the ankle's hinge, against the
            skeleton's reference pose: rolled onto its side or twisted round the shin. A real ankle gives some
            20-30 degrees that way (inversion, eversion, a little twist); far past that it reads as broken.
Quaternions are (x, y, z, w) tuples as FQuat; vectors (x, y, z), centimetres.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pose_math import dot, norm, qangle, qinv, qmul, qrot  # noqa: E402

# Bounds for a foot that does not read as broken, about the standing ~75: a human ankle points the toes some 50-55
# degrees and bends the shin over the foot some 40 (loaded, in a deep lunge); off the hinge it gives 20-30 at most.
FLEX_MIN = 18.0
FLEX_MAX = 117.0
OFF_HINGE_MAX = 35.0


def swing_twist(q, axis):
    """Split rotation q into a twist about axis and the swing left over; returns (twist degrees, swing degrees)."""
    a = norm(axis)
    p = dot((q[0], q[1], q[2]), a)
    twist = (a[0] * p, a[1] * p, a[2] * p, q[3])
    n = math.sqrt(dot(twist[:3], twist[:3]) + twist[3] * twist[3])
    if n < 1e-9:  # a half turn square to the axis: all swing
        return 0.0, 180.0
    twist = tuple(e / n for e in twist)
    swing = qmul(q, qinv(twist))
    return qangle(twist), qangle(swing)


def off_hinge_deg(calf_rot, foot_rot, calf_rot0, foot_rot0, hinge0):
    """How far the foot turns relative to the shin other than about the ankle's hinge, from the reference pose.

    calf_rot, foot_rot: the calf and foot bones' component-space rotations in the pose; calf_rot0, foot_rot0 the same in
    the reference pose; hinge0 the hinge axis in component space in the reference pose (hinge_axis of its points).
    """
    local = qmul(qinv(calf_rot), foot_rot)      # the foot in the calf's frame, now
    local0 = qmul(qinv(calf_rot0), foot_rot0)   # and in the reference pose
    delta = qmul(local, qinv(local0))           # the turn since, in the calf's frame
    hinge_in_calf = qrot(qinv(calf_rot0), hinge0)
    return swing_twist(delta, hinge_in_calf)[1]


def judge(flex, off_hinge):
    """The faults of one foot in one frame: a list of short names, empty when the ankle reads as whole."""
    faults = []
    if flex < FLEX_MIN:
        faults.append("toes_past_pointed")
    if flex > FLEX_MAX:
        faults.append("shin_past_bent")
    if off_hinge > OFF_HINGE_MAX:
        faults.append("off_hinge")
    return faults
