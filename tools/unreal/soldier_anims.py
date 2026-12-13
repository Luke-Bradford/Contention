"""Author the soldiers' combat animations (#378) on the template mannequin's skeleton, by script (CLAUDE.md rule 5).

The template set (Content/Characters/Mannequins, see STATUS.md) has a rifle idle, walk, jog, fire and hit reactions but no
kneeling or prone poses. This script builds them from the template's own rifle idle: the aimed upper body is kept and the
legs, hips and arms are moved with a small two-bone IK, so every pose holds the rifle the same way. setup_units.py then
retargets them to every soldier skeleton with the template's walk and deaths.

Run headless from the repo root (before setup_units.py, or with CONTENTION_UNITS_ONLY=anims after it):
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<abs path>/tools/unreal/soldier_anims.py" -unattended

Creates, under /Game/Units/SourceAnims (Content/ lives in Perforce, never git), sequences on SK_Mannequin:
  SRC_Kneel, SRC_KneelFire, SRC_KneelHit   kneeling aim: right knee down, left foot forward (the sim's halted posture is
                                           a crouch: indirect-fire.md 3, combat.md 2.1)
  SRC_Prone, SRC_ProneFire, SRC_ProneHit   lying on the belly, chest up on the elbows, rifle level (pinned, combat.md 4.4)
  SRC_Crawl                                the prone pose with knees drawn up in turn (a pinned man moving, speed x 0.2)
  SRC_Fire, SRC_Hit                        standing: the rifle idle plus the template's recoil / a light hit reaction
  SRC_Walk, SRC_Run                        the template's rifle walk and jog with the root motion taken out (the sim moves
                                           the man; the battle view scales the play rate by his speed)
  SRC_Death0..4                            the template deaths (MM_Death_*), then a fold to lying face down (#443); since
                                           #818 the game drops dead men as ragdolls and these are its fallback
  SRC_CrouchWalk                           (#818) the rifle walk bent low: hips 28 cm down, knees bent, stride 0.6 as long,
                                           trunk leaned into the rifle (careful pace, or moving under fire)
  SRC_Dive                                 (#818) dropping to the ground under fire: from the rifle stance onto the right knee,
                                           then falling forward onto the elbows into SRC_Prone's first frame (0.87 s)
  SRC_TurnLeft, SRC_TurnRight              (#818) the template's sideways rifle walks in place: stepping round on the spot
The clips are Epic's motion-captured template set (the rifle idle, walks, fire, hit reactions, deaths), posed by script;
the kneel, prone, crawl, crouch-walk and dive are key poses made from the captured idle and walk, not captures of their own.
Fire and hit are the template's additive clips (MM_Rifle_Fire, MM_HitReact_Front_Lgt_01) baked onto each pose: their
per-bone change from their own first frame, in each bone's frame, so recoil works lying down as well as standing.
Kneeling and prone hits take only the upper body's part (the legs stay where they are).
Mannequin space: +Y forward, +X the man's left, +Z up, centimetres.
"""
import math

import unreal

ROOT = "/Game/Units/SourceAnims"
TEMPLATE = "/Game/Characters/Mannequins/Anims"
IDLE = f"{TEMPLATE}/Rifle/MF_Rifle_Idle_ADS"
WALK = f"{TEMPLATE}/Rifle/Walk/MF_Rifle_Walk_Fwd"
WALK_LEFT = f"{TEMPLATE}/Rifle/Walk/MF_Rifle_Walk_Left"
WALK_RIGHT = f"{TEMPLATE}/Rifle/Walk/MF_Rifle_Walk_Right"
JOG = f"{TEMPLATE}/Rifle/Jog/MF_Rifle_Jog_Fwd"
FIRE = f"{TEMPLATE}/Rifle/MM_Rifle_Fire"
HIT = f"{TEMPLATE}/Rifle/HitReact/MM_HitReact_Front_Lgt_01"

APE = unreal.AnimPoseExtensions
AL = unreal.AnimationLibrary
eal = unreal.EditorAssetLibrary
WS = unreal.AnimPoseSpaces.WORLD
LS = unreal.AnimPoseSpaces.LOCAL
OPTS = unreal.AnimPoseEvaluationOptions()
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
# Bones below the waist: a kneeling or prone hit reaction leaves them alone.
UPPER_ROOTS = ("spine_01",)


def log(msg):
    unreal.log(f"[anims] {msg}")


# --- small vector and quaternion maths on tuples (quaternions are (x, y, z, w), as FQuat) ---
def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    n = length(a)
    return mul(a, 1.0 / n) if n > 1e-9 else (0.0, 0.0, 0.0)


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def qinv(q):
    return (-q[0], -q[1], -q[2], q[3])


def qrot(q, v):
    p = qmul(qmul(q, (v[0], v[1], v[2], 0.0)), qinv(q))
    return (p[0], p[1], p[2])


def qaxis(axis, deg):
    a = norm(axis)
    h = math.radians(deg) * 0.5
    s = math.sin(h)
    return (a[0] * s, a[1] * s, a[2] * s, math.cos(h))


def qbetween(u, v):
    """The shortest rotation taking direction u to direction v."""
    u, v = norm(u), norm(v)
    c = cross(u, v)
    w = 1.0 + dot(u, v)
    if w < 1e-6:  # opposite: any perpendicular axis
        c = cross(u, X) if abs(u[0]) < 0.9 else cross(u, Y)
        w = 0.0
    q = (c[0], c[1], c[2], w)
    n = math.sqrt(sum(e * e for e in q))
    return tuple(e / n for e in q)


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


def tracks(seq):
    return [str(n) for n in AL.get_animation_track_names(seq)]


def write(name, base, frames, make):
    """A new sequence ROOT/name on base's skeleton: frames frames at 30 fps, frame i's pose = make(i) (a Pose)."""
    path = f"{ROOT}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    seq = eal.duplicate_asset(base.get_path_name().split(".")[0], path)
    if seq is None:
        raise RuntimeError(f"cannot create {path}")
    names = tracks(base)
    keys = {n: ([], [], []) for n in names}
    for i in range(frames):
        pose = make(i)
        for n in names:
            t = pose.local(n)
            keys[n][0].append(t.translation)
            keys[n][1].append(t.rotation)
            keys[n][2].append(t.scale3d)
    seq.set_editor_property("enable_root_motion", False)
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket(unreal.Text(f"author {name}"))
    ctrl.set_number_of_frames(unreal.FrameNumber(frames - 1))
    for n in names:
        ctrl.set_bone_track_keys(n, *keys[n])
    ctrl.close_bracket()
    eal.save_loaded_asset(seq)
    log(f"{name}: {frames} frames ({frames / 30.0:.2f} s)")
    return seq


def delta_clip(seq):
    """Per-frame, per-bone change of an additive clip from its first frame, in each bone's own frame."""
    names = tracks(seq)
    first = Pose(seq, 0)
    q0 = {n: first.local(n).rotation for n in names}
    out = []
    for i in range(AL.get_num_frames(seq)):
        p = Pose(seq, i)
        d = {}
        for n in names:
            a, b = q0[n], p.local(n).rotation
            d[n] = qmul(qinv((a.x, a.y, a.z, a.w)), (b.x, b.y, b.z, b.w))
        out.append(d)
    return out


def descendants(seq, roots):
    """Bone names under (and including) any of roots, from a pose of seq."""
    p = APE.get_anim_pose_at_frame(seq, 0, OPTS)
    names = [str(n) for n in APE.get_bone_names(p)]
    keep = set(roots)
    ref = Pose(seq, 0)
    # A bone is below a root if moving the root moves it: test by turning each root a little.
    for r in roots:
        before = {n: ref.pos(n) for n in names}
        test = Pose(seq, 0)
        test.turn(r, qaxis(Z, 30))
        keep.update(n for n in names if length(sub(test.pos(n), before[n])) > 0.01)
    return keep


def apply_delta(pose, delta, only=None):
    for n, d in delta.items():
        if only is not None and n not in only:
            continue
        try:
            t = pose.local(n)
        except Exception:
            continue
        q = t.rotation
        pose.set_local_rot(n, qmul((q.x, q.y, q.z, q.w), d))


# --- the poses: each a function of the idle's frame, building on the rifle idle ---
def kneel(idle, f):
    p = Pose(idle, f)
    # Hips down to sitting on the right heel, a little forward over the front foot.
    p.move("pelvis", (0.0, 6.0, -42.0))
    # Front (left) foot planted ahead, shin near vertical, knee up and forward; flat on the ground.
    lf = p.rot("foot_l")
    hip_l = p.pos("thigh_l")
    p.ik("thigh_l", "calf_l", "foot_l", (hip_l[0] + 6.0, hip_l[1] + 40.0, 9.0), (0.1, 1.0, 0.6), lf)
    # Back (right) knee on the ground under the hip, foot behind it on its toes.
    hip_r = p.pos("thigh_r")
    rf = p.rot("foot_r")
    p.ik("thigh_r", "calf_r", "foot_r", (hip_r[0] - 6.0, hip_r[1] - 36.0, 12.0), (0.0, 0.4, -1.0), rf)
    # Toes down behind the heel: turn the foot so the ball sits below and behind the ankle.
    p.turn("foot_r", qbetween(sub(p.pos("ball_r"), p.pos("foot_r")), (0.0, -0.45, -1.0)))
    # Lean the trunk forward a little into the rifle, and take the lean back out of the aim at the upper chest.
    p.turn("spine_01", qaxis(X, -8.0))
    p.turn("spine_05", qaxis(X, 8.0))
    return p


PRONE_UNBLADE = 40.0  # degrees the rifle stance's bladed hips and shoulders are squared up before lying down
PRONE_CHEST = 28.0    # degrees the chest is raised off the ground on the elbows
PRONE_PELVIS_Z = 12.0


def prone(idle, f, crawl=None):
    p = Pose(idle, f)
    pelvis0 = p.pos("pelvis")
    # Square the body up (the standing rifle stance is bladed), then lie it face down along -Y.
    p.turn("pelvis", qaxis(Z, -PRONE_UNBLADE))
    p.turn("pelvis", qaxis(X, -90.0))
    p.set_world("pelvis", (pelvis0[0] - 4.0, -55.0, PRONE_PELVIS_Z), p.rot("pelvis"))
    # Legs a little apart, toes dug in (the tip already points the feet down into the ground).
    p.turn("thigh_l", qaxis(Z, -14.0))
    p.turn("thigh_r", qaxis(Z, 16.0))
    if crawl is not None:
        # Knees drawn up to the side in turn (crawl = phase 0..1), the hips rolling with them.
        s = math.sin(2 * math.pi * crawl)
        left, right = max(0.0, s), max(0.0, -s)
        p.turn("pelvis", qaxis(Y, 6.0 * s))
        p.turn("thigh_l", qaxis(Z, -45.0 * left))
        p.turn("calf_l", qaxis(Z, 80.0 * left))
        p.turn("thigh_r", qaxis(Z, 45.0 * right))
        p.turn("calf_r", qaxis(Z, -80.0 * right))
        p.move("pelvis", (0.0, 3.0 * math.cos(4 * math.pi * crawl), 0.0))
    # Chest up on the elbows, head up to look along the rifle.
    p.turn("spine_03", qaxis(X, PRONE_CHEST * 0.5))
    p.turn("spine_05", qaxis(X, PRONE_CHEST * 0.5))
    if crawl is not None:
        p.turn("spine_05", qaxis(Z, 5.0 * math.sin(2 * math.pi * crawl)))
    p.turn("neck_01", qaxis(X, (90.0 - PRONE_CHEST) * 0.45))
    p.turn("head", qaxis(X, (90.0 - PRONE_CHEST) * 0.45))
    p.turn("head", qaxis(Z, PRONE_UNBLADE * 0.6))
    # The rifle: swing the firing arm back up level and back onto the line of fire about the shoulder; the left hand
    # follows the rifle (it held the handguard: same place relative to the right hand).
    shoulder = p.pos("upperarm_r")
    swing = qmul(qaxis(Z, PRONE_UNBLADE), qaxis(X, 90.0 - PRONE_CHEST))
    hand_l, hand_l_rot = p.pos("hand_l"), p.rot("hand_l")
    p.turn("upperarm_r", swing)
    target = add(shoulder, qrot(swing, sub(hand_l, shoulder)))
    p.ik("upperarm_l", "lowerarm_l", "hand_l", target, (0.3, 0.0, -1.0), qmul(swing, hand_l_rot))
    return p


# --- deaths (#443): the template's death clips end bent over at the waist (pelvis ~85 cm, made to hand over to a
# ragdoll). Each SRC_Death<n> plays its template clip, then folds to lying face down on the ground and stays there.
DEATH_DIR = f"{TEMPLATE}/Death"
# (template clip, lying variant: head turned to the man's left (+1) or right (-1), arm up by the head (left, right),
# knee drawn up to the side (left, right)): five different bodies on the ground.
DEATHS = (
    ("MM_Death_Front_01", 1, (True, False), (False, True)),
    ("MM_Death_Front_02", -1, (False, True), (False, False)),
    ("MM_Death_Back_01", 1, (False, False), (True, False)),
    ("MM_Death_Left_01", 1, (True, True), (False, False)),
    ("MM_Death_Right_01", -1, (False, True), (True, False)),
)
DEATH_SETTLE = 12     # frames (0.4 s) from the clip's last frame to lying: falling, so it speeds up (t squared)
DEATH_HOLD = 6        # frames held still at the end (the clip does not loop: the last frame stays)
LIE_PELVIS_Z = 13.0   # cm: the pelvis bone of a man lying face down
LIE_FORWARD = 45.0    # cm the pelvis comes down ahead of where the clip left it (the knees fold, he falls forward)


def slerp(a, b, t):
    d = dot(a[:3], b[:3]) + a[3] * b[3]
    if d < 0.0:
        b, d = tuple(-e for e in b), -d
    if d > 0.9995:
        q = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(d)
        s = math.sin(th)
        wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
        q = tuple(wa * x + wb * y for x, y in zip(a, b))
    n = math.sqrt(sum(e * e for e in q))
    return tuple(e / n for e in q)


def blend(a, b, t, names):
    """a's bones moved toward b's by t (0..1), in each bone's local frame: translation lerped, rotation slerped."""
    out = Pose(None, 0, a.p.copy())
    for n in names:
        ta, tb = a.local(n), b.local(n)
        qa, qb = ta.rotation, tb.rotation
        q = slerp((qa.x, qa.y, qa.z, qa.w), (qb.x, qb.y, qb.z, qb.w), t)
        va, vb = ta.translation, tb.translation
        r = unreal.Transform()
        r.translation = unreal.Vector(va.x + (vb.x - va.x) * t, va.y + (vb.y - va.y) * t, va.z + (vb.z - va.z) * t)
        r.rotation = unreal.Quat(*q)
        r.scale3d = ta.scale3d
        out.set_local(n, r)
    return out


def lying(skeleton, last, head_side, arms, knees):
    """A man lying face down where the death clip's last frame (last, a Pose) leaves him bent over: built from the
    skeleton's reference pose (straight spine, arms and legs), laid along the way he was falling, the pelvis LIE_FORWARD
    ahead of where it was; the root bone stays where the clip left it."""
    p = Pose(None, 0, APE.get_reference_pose(skeleton))
    # Face down, head toward +Y (the mannequin faces +Y: forward goes to -Z, up to +Y, his left stays +X).
    p.turn("pelvis", qaxis(X, -90.0))
    p.set_world("pelvis", (0.0, 0.0, LIE_PELVIS_Z), p.rot("pelvis"))
    pelvis_y = p.pos("pelvis")[1]
    # Head turned to one side, cheek on the ground (a turn about the body's length, +Y; positive turns the face to -X).
    p.turn("neck_01", qaxis(Y, -35.0 * head_side))
    p.turn("head", qaxis(Y, -40.0 * head_side))
    for side, s, up in (("l", 1.0, arms[0]), ("r", -1.0, arms[1])):
        sh = p.pos(f"upperarm_{side}")
        if up:  # bent up beside the head, elbow out on the ground
            hand, pole = (sh[0] + s * 18.0, sh[1] + 28.0, 5.0), (s, -0.2, -0.1)
        else:   # down along the side, the hand by the hip, elbow out
            hand, pole = (s * 24.0, pelvis_y + 2.0, 5.0), (s, 0.0, 0.3)
        p.ik(f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}", hand, pole)
    for side, s, drawn in (("l", 1.0, knees[0]), ("r", -1.0, knees[1])):
        if drawn:  # knee drawn up out to the side, lying on the ground
            foot, pole = (s * 42.0, pelvis_y - 58.0, 9.0), (s, 0.4, 0.1)
        else:      # straight back, a little apart, near straight
            foot, pole = (s * 16.0, pelvis_y - 92.0, 9.0), (s * 0.2, 0.0, -1.0)
        p.ik(f"thigh_{side}", f"calf_{side}", f"foot_{side}", foot, pole)
        # Toes back along the ground, not dug into it.
        p.turn(f"foot_{side}", qbetween(sub(p.pos(f"ball_{side}"), p.pos(f"foot_{side}")), (s * 0.25, -1.0, -0.35)))
    # Lay him the way he was falling: the clip's last pelvis-to-head direction, flat.
    lp, lh = last.pos("pelvis"), last.pos("head")
    along = norm((lh[0] - lp[0], lh[1] - lp[1], 0.0))
    p.turn("root", qbetween(Y, along), (0.0, 0.0, 0.0))
    here = p.pos("pelvis")
    to = add((lp[0], lp[1], here[2]), mul(along, LIE_FORWARD))
    p.move("root", sub(to, here))
    # The root goes back to where the clip left it, the body (under the pelvis) staying put.
    pelvis_at, pelvis_rot = p.pos("pelvis"), p.rot("pelvis")
    p.set_world("root", last.pos("root"), last.rot("root"))
    p.set_world("pelvis", pelvis_at, pelvis_rot)
    return p


def deaths(idle):
    skeleton = idle.get_editor_property("skeleton")
    for d, (clip, head_side, arms, knees) in enumerate(DEATHS):
        src = unreal.load_asset(f"{DEATH_DIR}/{clip}")
        if src is None:
            raise RuntimeError(f"missing template death {clip} under {DEATH_DIR}")
        n = AL.get_num_frames(src)
        names = tracks(src)
        last = Pose(src, n - 1)
        lie = lying(skeleton, last, head_side, arms, knees)
        stats(f"Death{d} lying", lie)

        def make(i, src=src, n=n, names=names, last=last, lie=lie):
            if i < n:
                return Pose(src, i)
            t = min(1.0, (i - n + 1) / DEATH_SETTLE)
            return blend(last, lie, t * t, names)
        write(f"SRC_Death{d}", src, n + DEATH_SETTLE + DEATH_HOLD, make)


def stats(name, p):
    parts = {b: p.pos(b) for b in ("pelvis", "head", "hand_r", "hand_l", "lowerarm_r", "lowerarm_l", "calf_l", "calf_r",
                                   "foot_l", "foot_r", "ball_l", "ball_r")}
    log(f"{name}: " + ", ".join(f"{b} ({v[0]:.0f} {v[1]:.0f} {v[2]:.0f})" for b, v in parts.items()))


def baked_loop(base_pose, delta=None, only=None):
    """Frame i of a clip: base_pose(i) with the additive clip delta (looped) on top."""
    def make(i):
        p = base_pose(i)
        if delta:
            apply_delta(p, delta[i % len(delta)], only)
        return p
    return make


def in_place(src, name):
    """src with the root's travel taken out (the root bone kept at the origin)."""
    frames = AL.get_num_frames(src)
    travel = length(sub(Pose(src, frames - 1).pos("root"), Pose(src, 0).pos("root")))
    log(f"{name}: root travels {travel:.1f} cm in {src.get_play_length():.3f} s = {travel / src.get_play_length() / 100:.2f} m/s")

    def make(i):
        p = Pose(src, i)
        p.set_world("root", (0.0, 0.0, 0.0), p.rot("root"))
        return p
    return write(name, src, frames, make)


# --- #818: the crouch-walk, the drop to the ground, the steps round on the spot ---
CROUCH_DROP = 28.0     # cm the hips come down
CROUCH_STRIDE = 0.6    # the walk's feet, fore and aft of the hips, brought this much closer (ContentionUnitArt CrouchClipMps)
CROUCH_LEAN = 14.0     # degrees the trunk leans forward; the aim keeps half of it back at the upper chest


def crouch_walk(walk, f):
    """Frame f of the in-place walk, bent low: the feet keep their timing, closer in and under lowered hips."""
    p = Pose(walk, f)
    p.set_world("root", (0.0, 0.0, 0.0), p.rot("root"))
    feet = {s: (p.pos(f"foot_{s}"), p.rot(f"foot_{s}")) for s in ("l", "r")}
    hips_y = p.pos("pelvis")[1]
    p.move("pelvis", (0.0, 4.0, -CROUCH_DROP))
    for s, sx in (("l", 1.0), ("r", -1.0)):
        at, rot = feet[s]
        target = (at[0], hips_y + (at[1] - hips_y) * CROUCH_STRIDE, at[2])
        p.ik(f"thigh_{s}", f"calf_{s}", f"foot_{s}", target, (0.15 * sx, 1.0, 0.2), rot)
    p.turn("spine_01", qaxis(X, -CROUCH_LEAN))
    p.turn("spine_05", qaxis(X, CROUCH_LEAN * 0.5))
    return p


DIVE_KNEEL = 7      # frames (0.23 s) from the stance to down on the knee, leaning in
DIVE_FALL = 15      # frames (0.5 s) from the knee to lying on the elbows: falling, so it speeds up (t squared)
DIVE_HOLD = 4       # frames still at the end (the clip does not loop; SRC_Prone takes over from its first frame)


def smooth(t):
    return t * t * (3.0 - 2.0 * t)


def dive(idle):
    names = tracks(idle)
    stand = Pose(idle, 0)
    knee = kneel(idle, 0)
    knee.turn("spine_01", qaxis(X, -22.0))  # leaning into the fall
    down = prone(idle, 0)

    def make(i):
        if i < DIVE_KNEEL:
            return blend(stand, knee, smooth(i / DIVE_KNEEL), names)
        t = min(1.0, (i - DIVE_KNEEL + 1) / DIVE_FALL)
        return blend(knee, down, t * t, names)
    write("SRC_Dive", idle, DIVE_KNEEL + DIVE_FALL + DIVE_HOLD, make)


def main():
    idle, fire, hit = (unreal.load_asset(a) for a in (IDLE, FIRE, HIT))
    walk, jog = unreal.load_asset(WALK), unreal.load_asset(JOG)
    if None in (idle, fire, hit, walk, jog):
        raise RuntimeError("missing template animations under /Game/Characters/Mannequins (STATUS.md)")
    n_idle = AL.get_num_frames(idle)
    fire_d, hit_d = delta_clip(fire), delta_clip(hit)
    upper = descendants(idle, UPPER_ROOTS)
    shots = 3 * len(fire_d)  # three rounds a loop (~1.6 s): a soldier holds the firing pose ~1.5 s per shot event

    stand = (lambda i: Pose(idle, i % n_idle))
    kneel_at = (lambda i: kneel(idle, i % n_idle))
    prone_at = (lambda i: prone(idle, i % n_idle))
    stats("Kneel", kneel_at(0))
    stats("Prone", prone_at(0))

    write("SRC_Fire", idle, shots, baked_loop(stand, fire_d))
    write("SRC_Hit", idle, len(hit_d), baked_loop(stand, hit_d))
    write("SRC_Kneel", idle, n_idle, kneel_at)
    write("SRC_KneelFire", idle, shots, baked_loop(kneel_at, fire_d))
    write("SRC_KneelHit", idle, len(hit_d), baked_loop(kneel_at, hit_d, upper))
    write("SRC_Prone", idle, n_idle, prone_at)
    write("SRC_ProneFire", idle, shots, baked_loop(prone_at, fire_d))
    write("SRC_ProneHit", idle, len(hit_d), baked_loop(prone_at, hit_d, upper))
    crawl_frames = 48  # 1.6 s a cycle (one knee each side)
    write("SRC_Crawl", idle, crawl_frames, lambda i: prone(idle, i % n_idle, crawl=i / crawl_frames))
    in_place(walk, "SRC_Walk")
    in_place(jog, "SRC_Run")
    deaths(idle)
    # #818
    walk_frames = AL.get_num_frames(walk)
    write("SRC_CrouchWalk", walk, walk_frames, lambda i: crouch_walk(walk, i))
    dive(idle)
    for src_path, name in ((WALK_LEFT, "SRC_TurnLeft"), (WALK_RIGHT, "SRC_TurnRight")):
        src = unreal.load_asset(src_path)
        if src is None:
            raise RuntimeError(f"missing template animation {src_path}")
        in_place(src, name)
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log("done")


main()
