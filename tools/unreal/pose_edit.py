"""Pose editing by script on Unreal AnimPoses (#378, #818, #861): a Pose with world-space edits and two-bone IK, and the
ankle edits that keep a foot on its hinge (their maths in pose_math.py, tested without the editor). Used by
soldier_anims.py (the clips on the template mannequin) and setup_units.py (the kneeling contact pass on each soldier's
retargeted clips).
Mannequin space: +Y forward, +X the man's left, +Z up, centimetres. Quaternions are (x, y, z, w) tuples, as FQuat.
"""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pose_math import (add, dot, flex_deg, heel_lift, leg_out_of_ground, length, mul, norm, pitch_turn,  # noqa: E402
                       qbetween, qinv, qmul, qrot, sub)

APE = unreal.AnimPoseExtensions
AL = unreal.AnimationLibrary
WS = unreal.AnimPoseSpaces.WORLD
LS = unreal.AnimPoseSpaces.LOCAL
OPTS = unreal.AnimPoseEvaluationOptions()


class Pose:
    """An AnimPose with world-space edits: moving or turning a bone carries its children with it."""

    def __init__(self, seq, frame, pose=None):
        self.p = pose if pose is not None else APE.get_anim_pose_at_frame(seq, frame, OPTS)

    def set_local(self, bone, t):
        self.p = APE.set_bone_pose(self.p, t, bone, LS)

    def pos(self, bone):
        t = APE.get_bone_pose(self.p, bone, WS).translation
        return (t.x, t.y, t.z)

    def rot(self, bone):
        q = APE.get_bone_pose(self.p, bone, WS).rotation
        return (q.x, q.y, q.z, q.w)

    def local(self, bone):
        return APE.get_bone_pose(self.p, bone, LS)

    def set_world(self, bone, pos, rot):
        t = unreal.Transform()
        t.translation = unreal.Vector(*pos)
        t.rotation = unreal.Quat(*rot)
        t.scale3d = APE.get_bone_pose(self.p, bone, WS).scale3d
        self.p = APE.set_bone_pose(self.p, t, bone, WS)

    def set_local_rot(self, bone, rot):
        t = APE.get_bone_pose(self.p, bone, LS)
        t.rotation = unreal.Quat(*rot)
        self.p = APE.set_bone_pose(self.p, t, bone, LS)

    def turn(self, bone, q, pivot=None):
        """Turn a bone (and so its children) by world rotation q about pivot (default: the bone's own origin)."""
        p = self.pos(bone)
        if pivot is not None:
            p = add(pivot, qrot(q, sub(p, pivot)))
        self.set_world(bone, p, qmul(q, self.rot(bone)))

    def move(self, bone, offset):
        self.set_world(bone, add(self.pos(bone), offset), self.rot(bone))

    def aim(self, bone, child, target):
        """Turn bone so the direction to child points at target."""
        self.turn(bone, qbetween(sub(self.pos(child), self.pos(bone)), sub(target, self.pos(bone))))

    def ik(self, upper, lower, end, target, pole, end_rot=None):
        """Two-bone IK: put end at target (as near as the limb reaches), its middle joint toward pole."""
        keep = self.rot(end) if end_rot is None else end_rot
        a, b, c = self.pos(upper), self.pos(lower), self.pos(end)
        l1, l2 = length(sub(b, a)), length(sub(c, b))
        to = sub(target, a)
        d = min(max(length(to), abs(l1 - l2) + 0.1), l1 + l2 - 0.05)
        f = norm(to)
        cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))
        side = norm(sub(pole, mul(f, dot(pole, f))))
        knee = add(a, add(mul(f, l1 * cos_a), mul(side, l1 * math.sqrt(1 - cos_a * cos_a))))
        self.aim(upper, lower, knee)
        self.aim(lower, end, add(a, mul(f, d)))
        self.set_world(end, self.pos(end), keep)

    # --- the ankle (#861): a hinge with a little play. A foot turned by a world-space shortest arc rolls onto its side
    # (the kneeling back foot did, 60-80 degrees off the hinge), so foot edits go through these.
    def ankle_rel(self, side):
        """The foot's rotation relative to its calf (keep it from a pose to put the same ankle on a new shin)."""
        return qmul(qinv(self.rot(f"calf_{side}")), self.rot(f"foot_{side}"))

    def set_ankle(self, side, rel):
        """Set the foot's rotation relative to its calf (ankle_rel of another pose)."""
        foot = f"foot_{side}"
        self.set_world(foot, self.pos(foot), qmul(self.rot(f"calf_{side}"), rel))

    def leg(self, side):
        """Knee, ankle and ball positions of one leg (the calf, foot and ball bones' origins)."""
        return self.pos(f"calf_{side}"), self.pos(f"foot_{side}"), self.pos(f"ball_{side}")

    def flex(self, side):
        """Angle between the shin and the foot, degrees (pose_math.flex_deg)."""
        return flex_deg(*self.leg(side))

    def pitch_foot(self, side, toward):
        """Turn the foot about its ankle's hinge only, toward direction toward (pose_math.pitch_turn)."""
        q = pitch_turn(*self.leg(side), toward)
        if q is not None:
            self.turn(f"foot_{side}", q)

    def lift_heel(self, side, max_flex, pole):
        """Where the shin bends over the foot past max_flex, raise the heel: turn the foot about the ball (which stays
        planted) and bring the leg after the ankle, until the ankle is back inside max_flex (pose_math.heel_lift)."""
        thigh, calf, foot = (f"{b}_{side}" for b in ("thigh", "calf", "foot"))
        for _ in range(8):
            lift = heel_lift(*self.leg(side), max_flex)
            if lift is None:
                return
            q, ankle = lift
            self.ik(thigh, calf, foot, ankle, pole, qmul(q, self.rot(foot)))

    def legs_above_ground(self, ankle_z=7.0, knee_z=2.0):
        """Fold a leg that goes under the ground back above it (pose_math.leg_out_of_ground), the ankle as it was on the
        shin (keeping the foot's world rotation instead bent the ankle 80 degrees off its hinge). A bone-by-bone blend
        between two poses (kneeling to lying) swings a leg through the floor on the way (#861: 50 cm under in the dive)."""
        for side in ("l", "r"):
            thigh, calf, foot = (f"{b}_{side}" for b in ("thigh", "calf", "foot"))
            fix = leg_out_of_ground(self.pos(thigh), self.pos(calf), self.pos(foot), ankle_z, knee_z)
            if fix is not None:
                ankle = self.ankle_rel(side)
                self.ik(thigh, calf, foot, fix[0], fix[1])
                self.set_ankle(side, ankle)


def tracks(seq):
    return [str(n) for n in AL.get_animation_track_names(seq)]


def set_keys(seq, frames, make, label):
    """Write frames frames into seq's bone tracks (seq already has its skeleton and length): frame i = make(i) (a Pose)."""
    names = tracks(seq)
    keys = {n: ([], [], []) for n in names}
    for i in range(frames):
        pose = make(i)
        for n in names:
            t = pose.local(n)
            keys[n][0].append(t.translation)
            keys[n][1].append(t.rotation)
            keys[n][2].append(t.scale3d)
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket(unreal.Text(label))
    ctrl.set_number_of_frames(unreal.FrameNumber(frames - 1))
    for n in names:
        ctrl.set_bone_track_keys(n, *keys[n])
    ctrl.close_bracket()
