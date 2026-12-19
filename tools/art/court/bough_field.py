"""Field margins for the private tank study. No gameplay scattering or state choices."""

from math import cos, sin
from random import Random

from brew_track import axis, bank_edge as bank, far_edge as margin


def margin_trees():
    """Small trees on a ditch, older oak and evergreen cover on drier shoulders."""
    rng = Random(725)
    r, pick = rng.uniform, rng.choice
    # A break opposite the gate, then a wet stretch on the inside of the bend.
    for x, depth, name, scale in [
        (-97, 0.6, "oak_1", 1.09),
        (-89, -1.9, "pine_0", 0.83),
        (-83, 0.8, "pine_1", 0.91),
        (-78, -1.4, "birch_0", 0.72),
        (-71, 0.9, "pine_2", 0.79),
        (-58, -0.9, "alder_0", 0.73),
        (-54, 1.1, "alder_0", 0.94),
        (-48, -1.0, "birch_2", 0.73),
        (-31, 0.1, "birch_1", 0.86),
        (-25, -0.9, "birch_0", 0.78),
        (-19, 0.7, "oak_0", 0.82),
        (-13, -0.7, "birch_1", 0.64),
        (8, 0.4, "alder_0", 0.91),
        (13, -1.2, "alder_0", 0.67),
        (17, 0.6, "birch_0", 1.12),
        (27, -0.9, "oak_1", 0.92),
        (36, -1.4, "pine_1", 0.94),
        (40, 1.3, "pine_0", 0.77),
        (46, -0.1, "pine_2", 1.0),
        (49, 1.1, "birch_0", 0.93),
        (62, 0.1, "oak_0", 1.08),
        (81, 0.6, "birch_2", 0.85),
    ]:
        yield "tree_" + name, x, bank(x) + depth, scale, r(-180, 180)

    # The ends run out of shot. Tight pine stands open into a lower fringe
    # of volunteer birches on the meadow side of each wood.
    for x, y, tangent, count in [
        (-112, 41, 0.03, 35), (38, 30, -0.01, 38),
        (29, -69, 0.29, 51), (-134, -39, -0.36, 46),
    ]:
        taken = []
        for j in range(count):
            belt = 4.8 + 5.4 * (0.5 + 0.5 * cos(0.49 * j))
            u, v = j * 1.79 + r(-1.8, 1.8), r(-belt, belt)
            a, b = x + u, y + u * tangent + v
            if abs(b - axis(a)) < 7 or any((a - px)**2 + (b - py)**2 < 14 for px, py in taken):
                continue
            taken.append((a, b))
            edge = abs(v) / belt
            key = pick(["birch_0", "birch_1", "birch_2", "oak_0"]) if edge > 0.68 else pick(
                ["pine_0", "pine_1", "pine_2", "pine_1", "oak_1"])
            yield "tree_" + key, a, b, r(0.84, 1.23) * (1.0 - 0.27 * edge), r(-180, 180)


def scrub():
    rng = Random(1249)
    r = rng.uniform
    for first, end in [(-105, -69), (-60, -38), (-31, -8), (-4, 1), (4, 22), (26, 57), (61, 105)]:
        x = first
        while x < end:
            strength = r(0.54, 1.24)
            width = r(0.48, 1.77)
            for _ in range(rng.randint(3, 8)):
                u, v = x + r(-0.93, 0.98), r(-width, width)
                yield f"shrub_{rng.randrange(3)}", u, bank(u) + v, strength * r(0.57, 1.21), r(-180, 180)
            x += r(1.17, 2.3)
    for _, x, y, scale, _ in margin_trees():
        if abs(y - bank(x)) < 2 or rng.random() < 0.17:
            continue
        for _ in range(rng.randint(4, 13)):
            a, b = x + r(-5, 5), y + r(-5, 5)
            if abs(b - axis(a)) > 5:
                yield f"shrub_{rng.randrange(3)}", a, b, scale * r(0.53, 1.16), r(-180, 180)


def verge():
    # Knee-high clumps fade into the shorter cut. Leave the wheel paths
    # and the turret landing clear. The median grows outside the impact.
    rng = Random(4325)
    r = rng.uniform
    for _ in range(3500):
        x = r(-69, 69)
        zone = rng.random()
        if zone < 0.46:
            y = bank(x) + r(-1.67, 3.61)
        elif zone < 0.78:
            y = axis(x) + rng.choice([-1, 1]) * r(1.87, 5.16)
        elif zone < 0.92:
            y = margin(x) + r(-1.91, 2.53)
        else:
            y = axis(x)
        habitat = 0.55 * sin(0.62 * x + 0.79 * y) + 0.29 * sin(0.83 * y - 0.28 * x)
        if habitat < -0.46:
            continue
        for _ in range(rng.randint(3, 10)):
            a, b = x + r(-1.07, 1.05), y + r(-0.73, 0.79)
            lane = abs(b - axis(a))
            if lane < 2.03 and (lane > 0.67 or abs(a) < 5.5):
                continue
            s = r(0.61, 1.52) * (1.08 + 0.43 * habitat) if lane >= 2.03 else r(0.32, 0.79)
            if lane > 2.58 and rng.random() < 0.07:
                yield f"weeds_{rng.randrange(2)}", a, b, s * 0.73, r(-180, 180)
            else:
                yield f"grass_{rng.randrange(3)}", a, b, s, r(-180, 180)
