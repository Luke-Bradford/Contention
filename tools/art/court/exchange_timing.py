"""Presentation cues for the matched Vale takes. These never produce a game outcome."""

from math import exp, pi, cos, sin
from bodywork_rules import HIT, FPS

FIRST = -23
LAST = 156
COUNT = LAST - FIRST + 1
SPLIT = HIT["arch"]
STOP = HIT["door"]
DIVERGE = SPLIT - FIRST + 1
REGION = (360, 144, 560, 370)
CONTACTS = (HIT["glass"], HIT["arch"], HIT["door"])
TAKES = ("stopped", "moving")
# The film clock includes the approach before the original cab animation.
# Delay and width here describe a few visible frames at the game camera.
FLIGHTS = (2, 2, 3)
SOURCE = (22.72, -1.64, 0.002)
MISS = (2.82, -2.91, 0.035)


def frame(index):
    if not 0 <= index < COUNT:
        raise ValueError(index)
    return FIRST + index


def travel(f, moving):
    """Brake smoothly to the final pose or keep rolling after the second contact."""
    scale = 10.9 / (STOP - FIRST) ** 2
    t = max(0, STOP - f)
    if not moving or f <= SPLIT:
        return -scale * t * t
    u = (f - SPLIT) / FPS
    speed = 2 * scale * (STOP - SPLIT) * FPS
    return (
        -scale * (STOP - SPLIT) ** 2
        + speed * u
        + 5.3 * (u - (1 - exp(-u * 0.87)) / 0.87)
    )


def release(f, start, moving):
    """Carry the release translation into the world. Slide to rest independently."""
    origin = travel(start, moving)
    speed = (travel(start + 0.01, moving) - travel(start - 0.01, moving)) * FPS / 0.02
    t = max(0, min((f - start) / FPS, 1.12))
    return origin + speed * t * (1 - t / 2.24)


def path(f, moving):
    """The side lane starts at the sloped gateway beside the shop."""
    s = travel(f, moving)
    turn = max(0, s - 12.0)
    if not turn:
        return (s, 0.0, 0.0, 0.0, 0.0)
    a = min(pi / 2, turn / 7.0)
    x = 12.0 + 7.0 * sin(a)
    y = 7.0 - 7.0 * cos(a) + turn - 7.0 * a
    # Ground sample heights, in the assembly's graded local frame.
    grade = (
        (0.0, 0.0),
        (2.0, 0.024),
        (4.0, 0.045),
        (6.0, -0.064),
        (8.0, -0.23),
        (10.0, -0.36),
        (12.0, -0.60),
        (16.0, -0.75),
    )

    def z(t):
        for (start, lo), (end, hi) in zip(grade, grade[1:]):
            if t < end:
                return lo + max(0, (t - start) / (end - start)) * (hi - lo)
        return grade[-1][1]

    front = z(y + sin(a) * 2.7)
    rear = z(y - sin(a) * 2.7)
    return (x, y, (front + rear) * 0.5, a, (rear - front) / 5.4)
