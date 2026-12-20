"""Loose earth, crushed grass and leaf fall for the track study only."""

from math import cos, sin, tau
from random import Random

from brew_fittings import Metal, mul
from brew_track import axis, bed, wheel
from bough_field import margin_trees


def deposit(*, height=bed, trees=None, broken=False):
    rng = Random(9044)
    r = rng.uniform
    m = Metal()

    def blade(x, y, az, length, width, lift, tint):
        # Rest each end on the local surface. The middle arches over it.
        def at(t, side, up):
            a = x + t * length * cos(az) - side * width * sin(az)
            b = y + t * length * sin(az) + side * width * cos(az)
            return a, b, height(a, b) + up
        p = at(0, 0, 0.009)
        tip = at(1, 0, 0.024)
        m.face([p, at(0.46, -1, lift), tip], tint)
        m.face([p, tip, at(0.56, 0.82, lift)], mul(tint, 0.83))

    # Outward spray from the edges of both tracks. The tank faces -X.
    for side in (-1, 1):
        for _ in range(90):
            x = r(-4.2, 12.4)
            if x > 6 and rng.random() < 0.45:
                continue
            out = side if rng.random() < 0.81 else -side
            for _ in range(rng.randint(2, 6)):
                a = x + r(-0.39, 0.39)
                b = wheel(a, side) + out * r(0.33, 0.77)
                reach = r(0.042, 0.178)
                if broken:
                    # Darker, lower mud in the contact patch. Torn lips in
                    # the churned corners give way to isolated ejected clods.
                    patch = (.55 + .23*sin(2.79*x-side) + .21*cos(1.22*x+side))
                    reach *= .51+.56*patch
                    b += .29*out*(1.-patch)
                point = (a, b, height(a, b) + reach * r(0.27, 0.77))
                rim = []
                tint = mul((0.164, 0.106, 0.057), r(0.53, 1.38))
                if broken:
                    tint = mul((.104, .078, .049), .52+.84*patch)
                for j in range(5):
                    angle = j * tau / 5
                    u = a + cos(angle) * reach * r(0.63, 1.51)
                    v = b + sin(angle) * reach * r(0.41, 0.93)
                    rim.append((u, v, height(u, v) - 0.024))
                for j in range(5):
                    m.face([point, rim[j - 1], rim[j]], mul(tint, r(0.69, 1.19)))
                if out == side:
                    blade(a, b + side * reach, r(-0.6, 0.28), r(0.12, 0.48), r(0.012, 0.038),
                          r(0.026, 0.072), mul((0.234, 0.196, 0.082), r(0.54, 1.19)))

    for kind, x, y, s, _ in (margin_trees() if trees is None else trees):
        if abs(x) > 31 or abs(y) > 20 or "pine" in kind:
            continue
        # Pockets in the hollow on the lane side, with lighter scatter beyond.
        for j in range(19):
            u, v = x + r(-4.5, 3.0) * s, y + r(-1.3, 5.6) * s
            colour = (0.37, 0.173, 0.055) if "oak" in kind else (0.343, 0.244, 0.083)
            for _ in range(rng.randint(12, 28)):
                a, b = u + r(-0.93, 0.81), v + r(-0.56, 0.58)
                if abs(b - axis(a)) > 2.4:
                    blade(a, b, r(0, tau), r(0.073, 0.177), r(0.023, 0.063), r(0.022, 0.059),
                          mul(colour, r(0.52, 1.14)))
    return m
