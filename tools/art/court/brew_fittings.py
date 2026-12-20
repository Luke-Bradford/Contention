"""Ardent fitted detail study in local metres, +X forward, +Y right."""

from math import cos, sin, sqrt, tau
from random import Random

IRON = (0.064, 0.058, 0.045)
PAINT = (0.196, 0.171, 0.101)
RUBBER = (0.019, 0.016, 0.013)
RIM = (0.282, 0.259, 0.194)
GLASS = (0.023, 0.085, 0.092)
WEB = (0.088, 0.089, 0.046)


def add(a, b):
    return tuple(u + v for u, v in zip(a, b))


def mul(a, k):
    return tuple(u * k for u in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def unit(a):
    return mul(a, 1.0 / sqrt(sum(x * x for x in a)))


class Metal:
    def __init__(self):
        self.p = []
        self.tri = []
        self.rgb = []
        self.normals = []

    def face(self, pts, tint):
        j = len(self.p)
        a, b, c = pts[:3]
        n = unit(cross(add(b, mul(a, -1)), add(c, mul(a, -1))))
        self.p.extend(pts)
        self.rgb.extend([tint] * len(pts))
        self.normals.extend([n] * len(pts))
        for k in range(2, len(pts)):
            self.tri.extend((j, j + k, j + k - 1))

    def tube(self, a, b, r, tint, n=7, end=None):
        direction = unit(add(b, mul(a, -1)))
        u = unit(cross(direction, (0, 0, 1) if abs(direction[2]) < 0.9 else (0, 1, 0)))
        v = cross(direction, u)
        section = [add(mul(u, cos(i * tau / n)), mul(v, sin(i * tau / n))) for i in range(n)]
        left = [add(a, mul(w, r)) for w in section]
        right = [add(b, mul(w, r if end is None else end)) for w in section]
        for k in range(n):
            self.face([left[k - 1], left[k], right[k], right[k - 1]], tint)
        self.face(left[::-1], tint)
        self.face(right, tint)

    def pipe(self, pts, r, tint):
        for a, b in zip(pts, pts[1:]):
            self.tube(a, b, r, tint, 5)

    def box(self, centre, size, tint, yaw=0.0, pitch=0.0, edge=0.008):
        # Clipped corners and an exposed top chamfer. Metre-scale strips
        # otherwise vanish against the surrounding plate at grazing angles.
        x, y, z = mul(size, 0.5)
        d = min(edge, x * 0.45, y * 0.45, z * 0.48)

        def p(a, b, c):
            u = a * cos(pitch) - c * sin(pitch)
            return add(
                centre,
                (u * cos(yaw) - b * sin(yaw), u * sin(yaw) + b * cos(yaw), a * sin(pitch) + c * cos(pitch)),
            )

        def ring(h, inset):
            l = x - inset
            w = y - inset
            return [
                p(a, b, h)
                for a, b in (
                    (l - d, -w),
                    (l, -w + d),
                    (l, w - d),
                    (l - d, w),
                    (-l + d, w),
                    (-l, w - d),
                    (-l, -w + d),
                    (-l + d, -w),
                )
            ]

        bottom, side, cap = ring(-z, 0), ring(z - d, 0), ring(z, 0.77 * d)
        self.face(bottom[::-1], mul(tint, 0.74))
        for a, b, c in ((bottom, side, tint), (side, cap, mul(tint, 1.32))):
            for i in range(8):
                self.face([a[i - 1], a[i], b[i], b[i - 1]], c)
        self.face(cap, tint)

    def stack(self, x, y, layers):
        for z, h, r, s, col in layers:
            self.tube((x, y, z), (x, y, z + h), r, col, 16, s)


def armour(m, sign):
    # Section curves along the cheek. The lower edge of the cheek overlaps
    # the cast shell. A stepped outer plate shades the side of the turret.
    def wedge(outline, tint):
        pts = [(x, sign * y, z) for x, y, z in outline]
        centre = mul(tuple(map(sum, zip(*pts))), 1 / len(pts))
        for sequence in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)):
            face = [pts[i] for i in sequence]
            a, b, c, _ = face
            n = cross(add(b, mul(a, -1)), add(c, mul(a, -1)))
            if sum(v * (u - w) for u, v, w in zip(a, n, centre)) < 0:
                face.reverse()
            m.face(face, tint)

    wedge(
        [
            (1.54, 0.306, 0.131),
            (1.22, 1.082, 0.114),
            (-0.74, 1.352, 0.147),
            (-0.65, 0.35, 0.163),
            (1.362, 0.297, 0.659),
            (0.93, 0.91, 0.645),
            (-0.74, 1.117, 0.701),
            (-0.65, 0.41, 0.674),
        ],
        WEB,
    )
    wedge(
        [
            (1.788, 0.314, 0.336),
            (1.316, 1.124, 0.312),
            (0.42, 1.255, 0.31),
            (0.72, 0.342, 0.395),
            (1.365, 0.299, 0.734),
            (0.92, 0.969, 0.716),
            (0.36, 1.119, 0.745),
            (0.69, 0.33, 0.673),
        ],
        mul(PAINT, 0.88),
    )
    # Narrow panel joints along the sloping sides and front.
    for j in range(4):
        u = -0.78 + j * 0.51
        w = 1.349 - max(0, u + 0.18) * 0.126
        m.box(
            (u, sign * w, 0.368),
            (0.493, 0.153, 0.438),
            mul(PAINT, 0.71 + 0.084 * ((j + 1) % 3)),
            yaw=-sign * 0.115,
            edge=0.028,
        )
        m.box((u, sign * w, 0.587), (0.431, 0.175, 0.033), IRON, yaw=-sign * 0.115)
        m.tube((u, sign * w, 0.593), (u, sign * w, 0.623), 0.038, RIM, 6)
    for k in range(3):
        u = 1.55 - 0.145 * k
        w = 0.473 + 0.223 * k
        m.box(
            (u, sign * w, 0.60),
            (0.512, 0.246, 0.062),
            mul(PAINT, 0.78 + 0.16 * (k % 2)),
            yaw=sign * 0.557,
            pitch=-0.827,
            edge=0.022,
        )
    for k in range(2):
        u = -0.57 - 0.41 * k
        m.box((u, sign * 1.118, 0.69), (0.356, 0.253, 0.138), WEB, yaw=-sign * 0.058)
        m.box((u, sign * 1.118, 0.774), (0.394, 0.273, 0.046), PAINT, yaw=-sign * 0.058)
    m.pipe(
        [
            (-1.26, sign * 1.085, 0.478),
            (-1.26, sign * 1.46, 0.612),
            (-0.423, sign * 1.46, 0.612),
            (-0.423, sign * 1.318, 0.514),
        ],
        0.021,
        RIM,
    )


def turret(*, rolls=True):
    m = Metal()
    for sign in (-1, 1):
        armour(m, sign)
    # Mantlet with overlapping dust shield.
    m.box((1.576, 0, 0.462), (0.45, 0.677, 0.611), WEB, edge=0.072)
    m.box((1.805, 0, 0.454), (0.138, 0.596, 0.578), IRON, edge=0.046)
    for j in range(6):
        u = 1.821 + 0.058 * j
        m.tube(
            (u, 0, 0.417),
            (u + 0.049, 0, 0.417),
            0.296 - 0.018 * j,
            mul(WEB, 0.74 + j * 0.042),
            12,
            0.278 - 0.018 * j,
        )
    for side in (-1, 1):
        for x in (0.68, 1.042):
            m.pipe(
                [
                    (x - 0.058, 0.825 * side, 0.517),
                    (x - 0.053, 0.825 * side, 0.775),
                    (x + 0.053, 0.825 * side, 0.775),
                    (x + 0.058, 0.825 * side, 0.517),
                ],
                0.017,
                RIM,
            )
    # Extant hatches are on a 72 cm roof. Clear the existing two sights.
    x, y = 0.012, -0.567
    m.stack(
        x,
        y,
        [
            (0.754, 0.08, 0.372, 0.36, IRON),
            (0.821, 0.143, 0.368, 0.31, PAINT),
            (0.96, 0.048, 0.34, 0.34, IRON),
            (1.005, 0.068, 0.33, 0.29, PAINT),
            (1.072, 0.024, 0.22, 0.235, WEB),
        ],
    )
    for i in range(10):
        a = i * tau / 10
        dx, dy = cos(a), sin(a)
        m.box((x + 0.329 * dx, y + 0.329 * dy, 0.917), (0.078, 0.143, 0.108), IRON, a)
        m.box((x + 0.37 * dx, y + 0.37 * dy, 0.929), (0.01, 0.106, 0.064), GLASS, a)
        m.box((x + 0.27 * dx, y + 0.27 * dy, 1.071), (0.055, 0.042, 0.023), RIM, a)
    m.pipe(
        [(-0.12, -0.69, 1.08), (-0.12, -0.69, 1.155), (0.044, -0.69, 1.155), (0.044, -0.69, 1.08)],
        0.017,
        IRON,
    )
    # Offset sight with a glass recess and an overhanging eyebrow.
    m.stack(0.69, -0.51, [(0.926, 0.16, 0.169, 0.138, IRON), (1.072, 0.11, 0.16, 0.16, PAINT)])
    m.box((0.69, -0.51, 1.268), (0.308, 0.356, 0.244), WEB, 0.09, edge=0.038)
    m.box((0.841, -0.495, 1.273), (0.034, 0.283, 0.17), RUBBER, 0.09)
    m.box((0.861, -0.494, 1.284), (0.012, 0.224, 0.117), GLASS, 0.09)
    m.box((0.734, -0.51, 1.408), (0.384, 0.374, 0.042), PAINT, 0.09)
    m.pipe(
        [(0.46, -0.727, 0.928), (0.46, -0.727, 1.447), (0.86, -0.705, 1.447), (0.92, -0.705, 0.89)],
        0.022,
        IRON,
    )
    # Low pintle on the other hatch, cradle with shroud and side feed box.
    m.stack(-0.365, 0.58, [(0.753, 0.105, 0.296, 0.301, IRON), (0.852, 0.05, 0.294, 0.269, PAINT)])
    m.stack(-0.153, 0.787, [(0.764, 0.365, 0.079, 0.069, IRON), (1.08, 0.124, 0.109, 0.105, WEB)])
    m.box((-0.142, 0.795, 1.25), (0.643, 0.157, 0.18), IRON, -0.07)
    m.box((-0.194, 0.979, 1.22), (0.285, 0.226, 0.246), WEB, -0.07)
    m.box((-0.194, 0.979, 1.35), (0.301, 0.238, 0.031), PAINT, -0.07)
    m.tube((0.092, 0.775, 1.258), (0.678, 0.734, 1.312), 0.057, RUBBER, 8, 0.043)
    m.tube((0.66, 0.736, 1.312), (1.102, 0.702, 1.353), 0.024, IRON)
    m.tube((1.02, 0.71, 1.346), (1.14, 0.70, 1.357), 0.037, RUBBER)
    for x in (-0.82, -1.48):
        for s in (-1, 1):
            m.pipe(
                [
                    (x - 0.09, s * 0.954, 0.675),
                    (x - 0.09, s * 0.968, 0.815),
                    (x + 0.09, s * 0.968, 0.815),
                    (x + 0.09, s * 0.954, 0.675),
                ],
                0.014,
                IRON,
            )
    # Two spring bases and slightly bowed aerials. One is folded forward.
    for x, y, h in ((-1.22, -0.862, 1.54), (-1.39, 0.801, 1.02)):
        m.stack(x, y, [(0.69, 0.124, 0.065, 0.071, WEB), (0.80, 0.155, 0.038, 0.029, RUBBER)])
        m.tube((x, y, 0.925), (x - 0.061, y, 0.935 + h * 0.52), 0.014, IRON, 5, 0.011)
        m.tube((x - 0.061, y, 0.935 + h * 0.52), (x - 0.19, y + 0.065, 0.935 + h), 0.011, IRON, 5, 0.007)
    # Rack, individual canvas rolls, compressed ends and webbing.
    rng = Random(471)
    for i in range(5 if rolls else 0):
        v = -0.79 + 0.39 * i
        z = 0.813 + rng.uniform(-0.023, 0.038)
        r = rng.uniform(0.131, 0.177)
        col = rng.choice([WEB, PAINT, (0.14, 0.121, 0.078), (0.11, 0.114, 0.084)])
        m.tube((-1.93, v, z), (-1.263, v, z + 0.045), r, col, 9, 0.94 * r)
        m.tube((-1.952, v, z), (-1.922, v, z), 0.66 * r, mul(col, 0.72), 9, r)
        for u in (-1.79, -1.416):
            zz = z + 0.067 * (u + 1.93)
            m.tube((u, v, zz), (u + 0.046, v, zz + 0.003), r * 1.041, IRON, 9)
    for x in (-1.948, -1.249):
        m.tube((x, -0.987, 0.914), (x, 0.982, 0.914), 0.019, IRON)
        for y in (-0.96, 0.96):
            m.tube((x, y, 0.55), (x, y, 0.92), 0.022, WEB)
    for sign in (-1, 1):
        for j in range(4):
            u = -0.064 + 0.125 * j
            y = sign * (1.324 - 0.021 * j)
            m.tube((u, y, 0.46), (u + 0.144, y + sign * 0.216, 0.705), 0.055, WEB, 8)
            m.tube((u + 0.144, y + sign * 0.216, 0.705), (u + 0.147, y + sign * 0.221, 0.711), 0.044, RUBBER)
    return m


def hull(*, skirts=True):
    m = Metal()
    for s in (-1, 1):
        # Tow cables draped along the side deck and held off the running gear.
        for d in (0, 0.062):
            m.pipe(
                [
                    (-3.37, s * (1.51 + d), 1.571),
                    (-2.43, s * (1.615 + d), 1.646),
                    (-0.52, s * (1.574 + d), 1.604),
                    (1.29, s * (1.602 + d), 1.618),
                    (2.44, s * (1.476 + d), 1.602),
                ],
                0.024,
                IRON if d else RIM,
            )
        for j in range(7 if skirts else 0):
            x = -2.993 + j * 0.92
            m.box((x, s * 1.726, 1.412), (0.852, 0.122, 0.38), mul(PAINT, 0.63 + 0.18 * (j % 3)), edge=0.025)
            for k in (-0.29, 0.29):
                m.box((x + k, s * 1.747, 1.601), (0.09, 0.143, 0.083), IRON)
                m.tube((x + k, s * 1.789, 1.493), (x + k, s * 1.808, 1.493), 0.028, RIM, 6)
        m.box((3.418, s * 1.399, 1.598), (0.18, 0.319, 0.152), IRON)
        m.tube((3.492, s * 1.412, 1.609), (3.536, s * 1.412, 1.609), 0.068, RIM, 10)
        m.pipe(
            [
                (3.59, s * 1.22, 1.466),
                (3.59, s * 1.22, 1.739),
                (3.59, s * 1.594, 1.739),
                (3.59, s * 1.594, 1.49),
            ],
            0.021,
            WEB,
        )
        for j in range(3):
            x = 2.297 + j * 0.45
            z = 1.728 - 0.314 * (x - 2.297)
            m.box(
                (x, s * 0.653, z),
                (0.436, 1.18, 0.095),
                mul(PAINT, 0.71 + 0.046 * j),
                pitch=-0.278,
                edge=0.024,
            )
            for v in (0.174, 1.047):
                m.tube((x, v * s, z + 0.035), (x, v * s, z + 0.071), 0.028, RIM, 6)
        for j in range(5):
            y = s * (0.25 + 0.187 * j)
            m.box((2.858, y, 1.601), (0.316, 0.17, 0.061), IRON, pitch=-0.279)
            m.box((2.859, y, 1.644), (0.188, 0.127, 0.037), RUBBER, pitch=-0.279)
    for sign in (-1, 1):
        m.box((3.577, sign * 0.667, 1.37), (0.25, 0.271, 0.153), IRON, pitch=-0.28)
        m.pipe(
            [
                (3.625, sign * 0.582, 1.389),
                (3.794, sign * 0.595, 1.348),
                (3.807, sign * 0.721, 1.343),
                (3.619, sign * 0.731, 1.367),
            ],
            0.035,
            RIM,
        )
    # Splash guard and lifting lugs in front of the ring.
    for side in (-1, 1):
        m.box((2.048, side * 0.592, 1.848), (0.068, 1.007, 0.149), WEB, yaw=side * 0.076, pitch=-0.18)
        for u in (1.6, 2.0, 2.4):
            m.box((u, side * 1.344, 1.635), (0.359, 0.221, 0.066), IRON, pitch=-0.04)
            m.box((u, side * 1.344, 1.687), (0.246, 0.177, 0.058), WEB, pitch=-0.04)
        for j in range(7 if skirts else 0):
            u = -2.93 + j * 0.913
            m.box((u, side * 1.771, 1.136), (0.873, 0.084, 0.195), mul(RUBBER, 1.7), edge=0.015)
    for j in range(14):
        u = -3.44 + j * 0.085
        m.box((u, 0, 1.687 + 0.098 * (u + 3.44)), (0.057, 1.445, 0.075), IRON, pitch=0.102)
    return m
