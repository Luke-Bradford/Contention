"""Ardent bodywork in driving axes. Metres, +X forward, +Y outboard on the right."""

from math import cos, pi, sin
from random import Random

from brew_fittings import IRON, PAINT, RIM, RUBBER, WEB, Metal, hull, mul, turret

OLIVE = (.148, .148, .085)
STRAP = (.053, .048, .026)


def panel():
    """One double-skinned plate with a folded rubber apron. Mounted either way round."""
    m = Metal()
    m.box((0, -.007, .109), (.922, .113, .467), OLIVE, edge=.037)
    m.box((0, .051, .099), (.885, .034, .381), mul(PAINT, .91), edge=.016)
    # Stamped fold and a dark gasket at the bottom of the steel.
    m.box((0, .075, .248), (.801, .029, .037), OLIVE)
    m.box((0, .033, -.094), (.908, .092, .046), IRON)
    for side in (-1, 1):
        x = side * .307
        m.box((x, -.018, .345), (.113, .104, .062), IRON)
        m.tube((x - .052, -.018, .372), (x + .052, -.018, .372), .029, RIM, 8)
        for z in (.163, -.048):
            m.tube((x, .066, z), (x, .083, z), .030, IRON, 8)
            m.tube((x, .082, z), (x, .095, z), .017, RIM, 6)
    # Profile across the sheet. Thin edges, both faces, lifted bottom corners.
    def section(i):
        x = (i - 6.) * .073
        lift = .038 * (x / .44) ** 6 + .009 * sin(i * 1.2)
        d = .045 + .019 * sin(i * .85)
        return [(x, .022, -.10), (x, .050, -.10), (x, d + .013, -.257),
                (x, d + .021, -.481 + lift), (x, d, -.481 + lift), (x, d - .013, -.257)]

    last = section(0)
    m.face(last, RUBBER)
    for i in range(1, 13):
        row = section(i)
        for k in range(len(row)):
            tint = mul(RUBBER, 1.95 if k in (3, 4) else 1.18)
            m.face([last[k - 1], last[k], row[k], row[k - 1]][::-1], tint)
        last = row
    m.face(last[::-1], RUBBER)
    return m


def carrier():
    """Fixed brackets remain visible behind missing panels, even on the burnt hull."""
    m = hull(skirts=False)
    for sign in (-1, 1):
        m.box((-.09, sign * 1.74, 1.547), (6.86, .137, .096), STRAP, edge=.021)
        for j in range(7):
            x = -3 + .97 * j
            for side in (-1, 1):
                u = x + side * .307
                m.box((u, sign * 1.752, 1.593), (.127, .205, .044), IRON)
                m.tube((u - .047, sign * 1.828, 1.612), (u + .047, sign * 1.828, 1.612),
                       .026, OLIVE, 7)
        # Return over the end of each run. Quick-release mudguard and its stays.
        for x, tilt in ((3.46, -.49), (-3.52, .61)):
            m.box((x, sign * 1.53, 1.36), (.452, .613, .073), WEB, pitch=tilt, edge=.026)
            for y in (1.306, 1.732):
                m.box((x, sign * y, 1.405), (.439, .053, .036), PAINT, pitch=tilt)
            out = 1 if x > 0 else -1
            m.box((x + out * .203, sign * 1.53, 1.074), (.042, .584, .405), RUBBER, pitch=out * .21)
    return m


def rack(*, rolls=True):
    """Side baskets and lashed, irregular canvas on the moving turret."""
    m = turret(rolls=rolls)
    rng = Random(7196)
    for s in (-1, 1):
        # Four bent uprights support the basket behind the smoke projectors.
        for x in (-1.93, -1.59, -1.29, -1.056):
            m.pipe([(x, s * .877, .34), (x, s * 1.415, .417), (x, s * 1.508, .812)],
                   .021, IRON)
        for y, z in ((1.408, .428), (1.449, .608), (1.503, .801)):
            m.tube((-1.95, s * y, z), (-1.04, s * y, z), .021, OLIVE)
        # Press the bail in where the two webbing straps pull it against the rack.
        prev = None
        for k in range(25):
            u = k / 24.
            x = -1.97 + .93 * u
            band = k in (5, 6, 18, 19)
            radius = (.225 if s == -1 else .178) * (.74 + .26 * sin(pi * u) ** .27)
            ring = []
            for j in range(15):
                a = 2 * pi * j / 15
                r = radius * (.91 if band else 1.) * (1. + .082 * sin(4*a + 5*u) +
                                                      rng.uniform(-.037, .037))
                ring.append((x, s * 1.211 + cos(a) * r, .69 + .074 * (u - .5) + sin(a) * r))
            if prev is None:
                m.face(ring[::-1], STRAP)
            else:
                for j in range(15):
                    tint = STRAP if k in (6, 19) else mul(WEB if s == 1 else PAINT, rng.uniform(.69, .87))
                    m.face([prev[j - 1], prev[j], ring[j], ring[j - 1]], tint)
            prev = ring
        m.face(prev, STRAP)
    return m


def shapes():
    return (("Rail", carrier()), ("Rack", rack()), ("Plate", panel()))
