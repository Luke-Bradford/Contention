"""Late-autumn field trees. Metres, Z up, one opaque painted slot per plant."""

from math import cos, pi, sin
from random import Random

import numpy as np


HEIGHTS = {
    "birch": (12.6, 15.5, 18.1),
    "alder": (11.6,),
    "oak": (15.4, 18.5),
    "pine": (18.6, 20.5, 22.7),
    "shrub": (1.51, 1.96, 2.21),
    "grass": (0.29, 0.37, 0.39),
}
Z = np.array([0.0, 0.0, 1.0])
BARK = {
    "birch": (0.395, 0.363, 0.311),
    "oak": (0.119, 0.088, 0.065),
    "pine": (0.222, 0.111, 0.056),
    "alder": (0.093, 0.071, 0.056),
    "shrub": (0.137, 0.104, 0.073),
}
ANGLE = pi * (3 - 5 ** 0.5)


def keys():
    for species, heights in HEIGHTS.items():
        for index in range(len(heights)):
            prefix = "" if species in ("shrub", "grass") else "tree_"
            yield f"SM_{prefix}{species}_{index}", species, index


def ray(angle):
    return np.array((cos(angle), sin(angle), 0.0))


def unit(vec):
    return vec / np.linalg.norm(vec)


class Plant:
    def __init__(self, species, index):
        self.kind = species
        self.index = index
        self.rng = Random(f"bough916/{species}/{index}")
        self.rand = self.rng.uniform
        self.h = HEIGHTS[species][index]
        self.vertices, self.triangles, self.paint = [], [], []

    def stem(self, points, radii, tones, sides=4):
        # Transport the cross-section along the branch. Taper the cambium in
        # rings so forks stay joined and the same lit face turns with the bark.
        tangent = unit(points[1] - points[0])
        normal = unit(np.cross(tangent, ray(0.781)))
        angles = [i * 2 * pi / sides for i in range(sides)]
        ridges = [self.rand(0.68, 1.21) for _ in angles]
        for j, (p, radius, tone) in enumerate(zip(points, radii, tones, strict=True)):
            if j:
                tangent = unit(points[min(j + 1, len(points) - 1)] - points[j - 1])
            normal = unit(normal - tangent * normal.dot(tangent))
            across = np.cross(tangent, normal)
            base = len(self.vertices)
            for i, a in enumerate(angles):
                self.vertices.append(p + radius * (cos(a) * normal + sin(a) * across))
                self.paint.append(tone * ridges[i] * self.rand(0.79, 1.15))
                if j:
                    b, c = base + i, base + (i + 1) % sides
                    self.triangles.extend(((b - sides, c - sides, b), (b, c - sides, c)))

    def shoot(self, a, b, radius, tone):
        # Three faces on a twig. No back-face doubling over the whole tree.
        d = unit(b - a)
        u = radius * unit(np.array((-d[1], d[0], 0.0)))
        v = np.array((-d[2] * u[1], d[2] * u[0], d[0] * u[1] - d[1] * u[0]))
        j = len(self.vertices)
        self.vertices.extend((a + u, a - 0.5 * u + 0.866 * v, a - 0.5 * u - 0.866 * v, b))
        self.paint.extend((tone * 0.67, tone * 0.83, tone, tone * 1.21))
        self.triangles.extend(((j, j + 1, j + 3), (j + 1, j + 2, j + 3), (j + 2, j, j + 3)))

    def blade(self, a, direction, width, tone):
        # Fold each spray up along its midrib. The underside is open.
        u = width * unit(np.array((-direction[1], direction[0], 0.0)))
        j = len(self.vertices)
        self.vertices.extend((a, a + 0.41 * direction - u, a + direction,
                              a + 0.57 * direction + 0.77 * u - Z * width * 0.52))
        self.paint.extend((tone * 0.45, tone * 0.94, tone * 1.31, tone * 0.79))
        self.triangles.extend(((j, j + 1, j + 2), (j, j + 2, j + 3)))

    def spray(self, root, angle, length, tint):
        # A branchlet carries overlapping, offset fans. Pine is flattened
        # into tiers, the retained leaves of the oak catch more light above.
        r = self.rand
        pine = self.kind == "pine"
        pitch = r(-0.26, 0.48) if pine else r(-0.61, 0.87)
        nose = ray(angle)
        side = ray(angle + pi / 2)
        delta = length * (nose + pitch * Z)
        self.shoot(root, root + delta, 0.027 * length, tint)
        for j in range(10 if pine else 9):
            t = 0.035 + j * (0.094 if pine else 0.104)
            v = r(0.1, 0.31) * nose + side * (-1) ** j * r(0.14, 0.46) * (1.16 - 0.48 * t)
            z = r(-0.06, 0.25) if pine else r(-0.34, 0.36)
            self.blade(root + delta * t, length * (v + z * Z), length * (r(0.055, 0.113) if pine else r(0.068, 0.132)),
                       tint * (0.65 + 0.43 * t) * r(0.8, 1.18))

    def branch(self, p, angle, length, rise, bark, leaf):
        r = self.rand
        pine, oak = self.kind == "pine", self.kind == "oak"
        drop = self.kind == "birch"
        n = 6 if oak else 5
        path = [p]
        bend = r(-0.6, 0.6)
        for k in range(1, n + 1):
            f = k / n
            lift = rise + (f - 0.56) * (-0.92 if drop else 0.88)
            wobble = 0.56 if oak else 0.27
            d = ray(angle + f * bend + r(-wobble, wobble)) + Z * (lift + r(-wobble, wobble))
            path.append(path[-1] + length * d / n)
        radius = length * (0.025 if oak else 0.016)
        self.stem(path, [radius * (1 - 0.91 * j / n) for j in range(n + 1)], [bark] * (n + 1))
        for j in range(2 * n - 2):
            k = 2 + j // 2
            a = path[k] + (path[k - 1] - path[k]) * r(0.04, 0.93)
            face = angle + bend * k / n + (-1) ** j * r(0.38, 1.4)
            size = length * r(0.17, 0.46)
            upper = 0.11 if pine else r(0.15, 1.02)
            joint = a + size * 0.47 * (ray(face) + Z * upper)
            end = joint + size * 0.6 * (ray(face + r(-0.54, 0.54)) + Z * (upper - (0.87 if drop else 0.09)))
            self.stem([a, joint, end], [0.44 * radius, 0.29 * radius, 0.08 * radius], [bark] * 3, sides=3)
            lit = r(0.72, 1.2)
            for i in range(5 if pine else 6):
                t = (i + r(0.13, 0.93)) / (5 if pine else 6)
                b = a + 2 * t * (joint - a) if t < 0.5 else joint + (2 * t - 1) * (end - joint)
                az = face + (-1) ** i * r(0.26, 1.54)
                if pine or (oak and leaf is not None and self.rng.random() < 0.87):
                    self.spray(b, az, min(1.32 if pine else 1.01, 0.245 * length + 0.13) * r(0.7, 1.18), leaf * lit)
                    continue
                fall = r(-1.81, -0.22) if drop else r(0.03, 1.58)
                reach = r(0.11, 0.3) * length
                tip = b + reach * (ray(az) + Z * fall)
                self.shoot(b, tip, 0.019, bark * lit)
                for side in (-1, 1):
                    d = ray(az + side * r(0.28, 1.17)) + Z * fall
                    self.shoot(b + (tip - b) * r(0.4, 0.92), tip + reach * 0.51 * d, 0.012, bark * lit)

    def tree(self):
        r, h = self.rand, self.h
        oak, pine = self.kind == "oak", self.kind == "pine"
        silver = self.kind == "birch"
        timber = np.array(BARK[self.kind])
        base = np.array([0.067, 0.053, 0.041])
        twig = np.array([0.11, 0.074, 0.046])
        radius = (0.308 if oak else 0.223 if pine else 0.165) * (1 + 0.1 * self.index)
        start = r(0, 2 * pi)
        rings = [0, 0.018, 0.056, 0.11, 0.17] + [0.2 + i * 0.05 for i in range(17)]
        trunk = [Z * -0.068]
        drift = ray(start) * r(0.013, 0.037)
        for a, b in zip(rings, rings[1:]):
            lean = (0.26 if oak else 0.11) * (0.17 + b) * ray(start + 7 * b + r(-0.8, 0.8))
            trunk.append(trunk[-1] + (b - a) * h * (Z + drift + lean))
        colours = []
        for t in rings:
            bright = min(1, 3.8 * t + 0.1) * (1 - 0.83 * t ** 2 if silver else 1)
            colours.append(timber * bright + base * (1 - bright))
        widths = [radius * (1 - t * 0.98 + 0.6 * max(0, 1 - 23 * t)) for t in rings]
        self.stem(trunk, widths, colours, sides=10)
        for i in range(7):
            a = ray(i * 0.9)
            self.shoot(trunk[2] * 0.63, a * r(2.1, 3.3) * radius - Z * 0.09, 0.83 * radius, base)
        # Dead lower limbs and broken nubs below the living crown.
        first = (9, 7, 10)[self.index] if pine else 5 if oak else 6
        for k in range(4, first + 1):
            self.shoot(trunk[k], trunk[k] + ray(start - k * ANGLE) * r(0.32, 0.87) + Z * r(-0.25, 0.18),
                       0.23 * radius, base)
        limbs = 29 if pine else 24 if oak else 31
        for j in range(limbs):
            u = (j + r(0.0, 0.92)) / limbs
            k = first + u * (len(trunk) - 1 - first)
            p = trunk[int(k)] + (trunk[int(k) + 1] - trunk[int(k)]) * (k % 1)
            # Vary the habit of each tree and leave a sparsely grown, sheltered side.
            angle = start + ANGLE * j + r(-0.37, 0.39)
            weight = 0.88 + 0.18 * cos(angle - start) + 0.1 * sin(3 * angle)
            span = 0.376 if oak else (0.21, 0.17, 0.198)[self.index] if pine else 0.229
            size = h * span * r(0.66, 1.15) * (1.08 - 0.82 * u ** 3) * weight
            if silver:
                size *= (0.92, 0.78, 1.06)[self.index]
            colour = None
            if pine:
                colour = np.array([0.059, 0.081, 0.042]) * r(0.77, 1.22) * (0.97 + 0.21 * u)
            elif oak and self.rng.random() < (0.69, 0.46)[self.index]:
                colour = np.array([0.211, 0.117, 0.057]) * r(0.62, 1.15)
            rise = r(-0.27, 0.14) + 0.56 * u if pine else r(0.03, 0.57) + u * 0.46
            self.branch(p, angle, size, rise, twig if silver else timber * 0.76, colour)

    def scrub(self):
        r = self.rand
        timber = np.array(BARK["shrub"])
        leaf = np.array([0.209, 0.128, 0.052])
        # Stems grow from one stool, arch outwards and split close to the tip.
        for j in range(14):
            angle = j * ANGLE + r(-0.32, 0.32)
            axis = ray(angle)
            along = ray(angle + pi / 2)
            foot = axis * r(0.07, 0.31) - 0.051 * Z
            rise = self.h * r(0.46, 0.94)
            joint = foot + Z * rise * 0.62 + axis * r(0.19, 0.38)
            tip = joint + Z * rise * 0.38 + axis * r(0.11, 0.51) + r(-0.24, 0.24) * along
            self.stem([foot, joint, tip], [0.035, 0.021, 0.005], [0.49 * timber, timber, timber])
            for i in range(7):
                p = joint + (tip - joint) * r(0.02, 1.0)
                az = angle + (-1) ** i * r(0.15, 1.84)
                if self.rng.random() < (0.04, 0.17, 0.31)[self.index]:
                    self.spray(p, az, r(0.19, 0.41), leaf * r(0.66, 1.24))
                else:
                    end = p + ray(az) * r(0.11, 0.32) + Z * r(0.08, 0.54)
                    self.shoot(p, end, 0.018, timber)
                    self.shoot(0.5 * (p + end), end + 0.146 * along * (-1) ** i, 0.009, timber)

    def grass(self):
        r = self.rand
        straw = np.array([0.282, 0.214, 0.094])
        green = np.array([0.137, 0.142, 0.058])
        for i in range(9):
            a = i * ANGLE
            root = r(0.06, 0.27) * ray(a) - 0.03 * Z
            tint = straw if self.rng.random() < (0.32, 0.68, 0.86)[self.index] else green
            for j in range(5):
                v = ray(a + j * ANGLE) * r(0.07, 0.26)
                self.blade(root, Z * self.h * r(0.43, 1.13) + v, r(0.009, 0.026), tint * r(0.64, 1.24))

    def build(self):
        if self.kind == "grass":
            self.grass()
        elif self.kind == "shrub":
            self.scrub()
        else:
            self.tree()
        v = np.asarray(self.vertices)
        scale = self.h / max(v[:, 2])
        v *= scale
        return v, np.asarray(self.triangles), np.asarray(self.paint)
