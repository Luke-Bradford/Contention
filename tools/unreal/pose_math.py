"""Vector and quaternion maths for posing the soldiers by script, and the leg edits that keep an ankle on its hinge
(#861). Plain Python, no editor: pose_edit.py applies these to Unreal AnimPoses, foot_rules.py measures with them, and
test_pose_math.py runs in CI.
Mannequin space: +Y forward, +X the man's left, +Z up, centimetres. Quaternions are (x, y, z, w) tuples, as FQuat.
"""
import math

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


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


def qangle(q):
    """The rotation angle of a unit quaternion, degrees, 0..180."""
    w = min(1.0, abs(q[3]))
    return math.degrees(2.0 * math.acos(w))


def angle_deg(u, v):
    u, v = norm(u), norm(v)
    return math.degrees(math.acos(max(-1.0, min(1.0, dot(u, v)))))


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


# --- the ankle as a hinge (#861) ---
def flex_deg(knee, ankle, ball):
    """Angle between the shin (knee to ankle) and the foot (ankle to ball), degrees: ~75 standing on the mannequin and
    the soldiers, smaller with the toes pointed, larger with the shin bent over a flat foot."""
    return angle_deg(sub(ankle, knee), sub(ball, ankle))


def hinge_axis(knee, ankle, ball):
    """The ankle's hinge axis in a pose: square to both the shin and the foot (zero if they are in line)."""
    return norm(cross(sub(ankle, knee), sub(ball, ankle)))


def pitch_turn(knee, ankle, ball, toward):
    """The turn of the foot about its ankle's hinge only that points the ball as near to direction toward as the hinge
    lets it (no roll onto its side, no twist round the shin); None when the hinge or the target is undefined. A plain
    shortest-arc turn to toward would roll the foot whenever toward lies off the leg's plane."""
    h = hinge_axis(knee, ankle, ball)
    t = sub(toward, mul(h, dot(toward, h)))
    if length(h) < 0.5 or length(t) < 1e-6:
        return None
    return qbetween(sub(ball, ankle), t)


def heel_lift(knee, ankle, ball, max_flex):
    """Where the shin bends over the foot past max_flex: the turn of the foot about the ball (which stays put) that takes
    the excess out, and where the ankle goes with it (the heel comes up). None when the ankle is inside max_flex."""
    over = flex_deg(knee, ankle, ball) - max_flex
    if over <= 0.25:
        return None
    q = qaxis(hinge_axis(knee, ankle, ball), -over)  # the foot toward the shin: toes pointed, heel up
    return q, add(ball, qrot(q, sub(ankle, ball)))


def leg_out_of_ground(hip, knee, ankle, ankle_z, knee_z):
    """For a leg that goes under the ground (ankle below ankle_z or knee below knee_z): where to put the ankle (raised
    to ankle_z, same x and y) and the pole for the knee (toward where it was, and up). None for a leg above it."""
    if ankle[2] >= ankle_z and knee[2] >= knee_z:
        return None
    axis = norm(sub(ankle, hip))
    out = sub(sub(knee, hip), mul(axis, dot(sub(knee, hip), axis)))
    return (ankle[0], ankle[1], max(ankle[2], ankle_z)), add(norm(out), Z)
