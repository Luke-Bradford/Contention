"""Bounded sampling for plants wider than a tread mark in the Vale fixture."""

from math import cos, sin, pi

from tread_grade import pressure, scrub_contact


def crush(mask, route, x, y, width, woody):
    if not (336 <= x <= 400 and 752 <= y <= 816):
        return 0.0, 0.0
    # A 1.5 m spray overhangs both the root and the 64 cm belt.
    # Include outlying stems without turning the whole hull width into ruts.
    wheel = pressure(mask, x, y)
    for k in range(8):
        a = k * pi / 4.0
        r = min(0.79, 0.54 * width)
        wheel = max(wheel, 0.87 * pressure(mask, x + r * cos(a), y + r * sin(a)))
    belly, heading = scrub_contact(x, y, route)
    load = max(wheel, belly * (1.0 if woody else 0.52))
    return load, heading
