"""Subdivide only touched two-metre cells. Stitch their neighbours to the same edge vertices."""

from hashlib import sha256
from math import cos, radians, sin

from tread_grade import on_mesh

WEST, EAST, SOUTH, NORTH, RATE = 321, 419, 760, 808, 8
WIDTH = (EAST - WEST) * RATE + 1
SIDE = 2 * RATE
EMPTY = (0, 0, 0, 0)
PIN = "ee7f14a32d5cf019e73a739c91e214b930b8b9270070ebd4d988ea2863d49e57"


PARK = 376., 789.45, radians(11.4)


def belt(x, y):
    """Static sample of two 64 cm belts at the one parked pose, with a soft edge."""
    east, north, angle = PARK
    dx, dy = x - east, y - north
    u = dx * cos(angle) + dy * sin(angle)
    v = dy * cos(angle) - dx * sin(angle)
    pad = max(abs(u + .095) - 2.885, abs(abs(v) - 1.49) - .32)
    return min(1., max(0., .59 - pad / .17))


class Grade:
    def __init__(self, raw, z, *, contact=belt):
        if len(raw) != WIDTH * ((NORTH - SOUTH) * RATE + 1) * 4 or sha256(raw).hexdigest() != PIN:
            raise ValueError("Wrong lane profile")
        self.z = z
        self.contact = contact
        self.raw = raw
        self.cells = set()
        for y in range(SOUTH, NORTH, 2):
            for x in range(WEST, EAST, 2):
                if any(self.node(x * RATE + i, y * RATE + j) != EMPTY
                       for j in range(SIDE + 1) for i in range(SIDE + 1)):
                    self.cells.add((x, y))

    def node(self, i, j):
        if not (WEST * RATE <= i <= EAST * RATE and SOUTH * RATE <= j <= NORTH * RATE):
            return EMPTY
        k = 4 * (i - WEST * RATE + WIDTH * (j - SOUTH * RATE))
        return self.raw[k] - 128 - round(26 * self.contact(i / RATE, j / RATE)), self.raw[k + 1], self.raw[k + 2], self.raw[k + 3]

    def height(self, x, y):
        # Interpolate over the same SW to NE diagonal as the refined triangles.
        i, j = int(x * RATE), int(y * RATE)
        u, v = x * RATE - i, y * RATE - j
        far = self.node(i + 1, j) if u > v else self.node(i, j + 1)
        mm = ((1 - max(u, v)) * self.node(i, j)[0] + min(u, v) * self.node(i + 1, j + 1)[0]
              + abs(u - v) * far[0])
        return on_mesh(self.z, x, y) + mm * .001

    def tiles(self, x, y):
        """Yield integer lattice triangles with the original winding."""
        u, v = x * RATE, y * RATE
        if (x, y) in self.cells:
            for j in range(v, v + SIDE):
                for i in range(u, u + SIDE):
                    yield (i, j), (i + 1, j), (i + 1, j + 1)
                    yield (i, j), (i + 1, j + 1), (i, j + 1)
            return
        a, b = (u, v), (u + SIDE, v)
        c, d = (u + SIDE, v + SIDE), (u, v + SIDE)
        edges = ((a, 1, 0, (x, y - 2)), (b, 0, 1, (x + 2, y)),
                 (c, -1, 0, (x, y + 2)), (d, 0, -1, (x - 2, y)))
        if all(cell not in self.cells for _, _, _, cell in edges):
            yield a, b, c
            yield a, c, d
            return
        centre = u + RATE, v + RATE
        for (i, j), dx, dy, neighbour in edges:
            step = 1 if neighbour in self.cells else SIDE
            for k in range(0, SIDE, step):
                yield centre, (i + dx * k, j + dy * k), (i + dx * (k + step), j + dy * (k + step))


def fringe(grade, *, parked=True):
    """Small tufts on raised dry ground. Avoid wheel depressions and shoulders under the parked hull."""
    from random import Random
    rng = Random(816)
    for i in range(WEST * RATE, EAST * RATE, 2):
        for j in range(SOUTH * RATE, NORTH * RATE, 2):
            h, apron, crown, lip = grade.node(i, j)
            if h < 10 or (apron > 30 and crown < 85):
                continue
            if crown < 85 and lip < 77:
                continue
            if rng.random() > (.37 * lip + .29 * crown) / 255.:
                continue
            x, y = i / RATE, j / RATE
            if parked and abs(x - 376) < 4.2 and abs(y - 789.45) < 3.1:
                continue
            key = rng.choice(("Seed", "Trash")) if crown else rng.choice(("Bent", "Straw"))
            width = rng.uniform(.32, .72)
            yield key + "_" + str(rng.randrange(2)), x, y, rng.uniform(-.15, .55), width, width * (.91 if crown else .74)
