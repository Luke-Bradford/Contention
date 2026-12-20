"""Presentation fixture for the #1220 clip comparison. No gameplay decisions."""

from math import cos, hypot, pi, sin, radians, sqrt
from random import Random
from typing import NamedTuple

# The nine reported mortar centres, in cells, from the three-screen test.
# Translate the middle cluster left of the tank on the Vale study ground.
CELLS = (
    (200, 183),
    (227, 214),
    (251, 184),
    (196, 191),
    (227, 194),
    (255, 204),
    (197, 201),
    (224, 204),
    (251, 204),
)
RADIUS = 17.0
LEAN = 0.15
WX, WY = sin(radians(60)), cos(radians(60))


def fade(x):
    u = min(1.0, max(0.0, x))
    return u * u * (3.0 - 2.0 * u)


class Puff(NamedTuple):
    x: float
    y: float
    width: float
    opacity: float
    phase: float


def puffs(seed, now, age=16.0, density=1.0, radius=RADIUS, top=18.0):
    """Representative full-size clouds, using our own random draws.

    Follow the dimensions, dome and travel limits in ContentionSmoke.
    The in-game actor owns placement, age, visibility and density.
    """
    if min(density, age, radius, top) <= 0:
        return
    rng = Random(5140 + seed)
    count = min(40, max(6, round(4 * (RADIUS * 0.91 / (0.44 * 0.75 * top)) ** 2)))
    minimum = max(2.0, 0.3 * top / 0.91)
    spin = 2 * pi * rng.random()
    for k in range(count):
        edge = sqrt((k + rng.uniform(0.2, 0.8)) / count) * max(0.0, radius - 0.5) / radius
        bearing = spin + k * 2.39996323 + rng.uniform(-0.3, 0.3)
        x, y = radius * edge * cos(bearing), radius * edge * sin(bearing)
        height = top * (1.0 - 0.45 * edge * edge) * rng.uniform(0.85, 1.15) * (0.5 + 0.5 * fade(age / 6.0))
        offset = rng.random()
        cycle = 8 * rng.uniform(0.8, 1.25)
        drift = 1.0 - fade((edge - 0.5) / 0.4)
        lo, hi = 0.0, height / 0.91
        for _ in range(20):
            width = (lo + hi) / 2
            tip = drift + 0.91 * width * LEAN
            reach = max(hypot(x - drift * WX, y - drift * WY), hypot(x + tip * WX, y + tip * WY))
            if reach + 0.44 * width <= radius:
                lo = width
            else:
                hi = width
        if lo < minimum:
            continue
        t = (now / cycle + offset) % 1
        weight = 0.95 * min(1.0, density) * fade(age) * fade(4 * min(t, 1 - t))
        distance = (2 * t - 1) * drift
        yield Puff(x + distance * WX, y + distance * WY, lo, weight, (now / 10 + offset) % 1)


def centres():
    return [(370 + 2 * (x - 227), 801 + 2 * (y - 204)) for x, y in CELLS]


def camera_axes(pitch):
    """Billboard axes for a north-facing camera in Unreal world coordinates."""
    p = radians(pitch)
    # Project the upward, wind-leaning stem onto screen right and screen up.
    a = LEAN * WX
    b = cos(p) + sin(p) * LEAN * WY
    length = hypot(a, b)
    c, s = b / length, a / length
    return (c, s * sin(p), -s * cos(p)), (-s, c * sin(p), -c * cos(p)), (0, cos(p), sin(p))
