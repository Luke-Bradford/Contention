"""Ground contact for the staged camera comparison. All coordinates are metres."""

from math import cos, exp, sin, tan, radians, sqrt


def ramp(v):
    x = max(0.0, min(1.0, v))
    return x * x * (3.0 - 2.0 * x)


def axis(x):
    bend = 3.5 * sin(0.073 * x) + 1.1 * sin(0.15 * x + 0.2)
    centre = -tan(radians(16)) * x + ramp((abs(x) - 4.0) / 26.0) * bend
    # The far bends turn parallel to the bank before reaching the ditch.
    # Keep the centre on the landing flat for the full throw.
    low = bank_edge(x) + 6.75
    high = far_edge(x) - 4.55
    return min(high, max(low, centre))


def bank_edge(x):
    return -10.5 + sin(0.2 * x) * 0.98 - 0.22 * x


def far_edge(x):
    return 7.1 - 0.176 * x + 1.53 * sin(0.1 * x + 0.23)


def wheel(x, side):
    return axis(x) + side * (1.46 + 0.062 * sin(0.83 * x + side)) + 0.09 * sin(0.44 * x)


def bed(x, y):
    cross = y - axis(x)
    wide = abs(cross)
    u = min(abs(y - wheel(x, -1.0)), abs(y - wheel(x, 1.0)))
    cut = exp(-((u / 0.40) ** 4))
    lip = exp(-(((u - 0.52) / 0.17) ** 2))
    grain = 0.012 * sin(x * 5.0 - y * 3.0) + 0.014 * sin(7.0 * y + 2.0 * x) + 0.009 * cos(9.0 * x - 8.0 * y)
    tread = (0.103 + 0.038 * sin(0.63 * x + cross)) * (1.0 - cut) + 0.035 * lip + grain
    # Limit the height of the central ridge under the belly pan.
    base = 0.082 + 0.022 * sin(0.56 * x + 0.33 * y)
    near = ramp((wide - 2.0) / 1.5)
    h = tread * (1.0 - near) + base * near
    # Flat landing around the turret. The bank and drainage hollow are beyond it.
    lateral = ramp((wide - 5.0) / 8.0)
    shoulder = bank_edge(x)
    bank = exp(-(((y - shoulder) / 1.84) ** 2)) * (0.54 + 0.23 * sin(0.42 * x - 0.5))
    ditch = -0.31 * exp(-(((y - shoulder - 2.8) / 1.03) ** 2))
    roll = (
        0.74 * sin(0.081 * y + 0.066 * x) + 0.39 * sin(0.31 * y - 0.11 * x) + 0.15 * cos(0.46 * x + 0.32 * y)
    )
    return h + bank + ditch + lateral * roll


def profile(x, y, height=bed):
    step = 0.09
    a = (height(x - step, y) - height(x + step, y)) / (2 * step)
    b = (height(x, y - step) - height(x, y + step)) / (2 * step)
    w = 1.0 / sqrt(1.0 + a * a + b * b)
    return height(x, y), (w * a, w * b, w)


def offsets(inner, step, mid, outer):
    one = [k * step for k in range(1, inner + 1)]
    for count, inc in ((mid, 0.55), (outer, 2.0)):
        last = one[-1]
        one.extend(last + inc * k for k in range(1, count + 1))
    return [-x for x in reversed(one)] + [0.0] + one


def surface(*, height=bed):
    xs = offsets(106, 0.21, 26, 52)
    ys = offsets(37, 0.105, 29, 74)
    coords, normals, faces = [], [], []
    stride = len(xs)
    for j, d in enumerate(ys):
        for i, x in enumerate(xs):
            y = axis(x) + d
            z, n = profile(x, y, height)
            coords.append((100 * x, 100 * y, 100 * z))
            normals.append(n)
            if i and j:
                k = j * stride + i
                faces.extend((k - stride - 1, k - 1, k - stride, k - 1, k, k - stride))
    return coords, normals, faces


def cover(x, y):
    """Vertex masks for exposed soil and standing water in the deepest impressions."""
    lane = y - axis(x)
    offset = min(abs(y - wheel(x, -1.0)), abs(y - wheel(x, 1.0)))
    ripple = 0.13 * sin(x * 2.35 - y * 4.7) + 0.07 * cos(x * 5.4 + y * 3.3) + 0.14 * cos(x * 0.84 - y)
    soil = 1.0 - ramp((offset - 0.29 + ripple) / 0.75)
    churn = (0.26 + 0.16 * cos(0.82 * x + lane) + 0.075 * sin(2.5 * y - x)) * (
        1.0 - ramp((abs(lane) - 1.72) / 0.9)
    )
    water = ramp((0.48 - offset + 0.34 * ripple) / 0.22) * ramp(
        (sin(0.58 * x + 0.48 * y) + 0.54 * sin(1.18 * x) - 0.2) / 0.7
    )
    # On higher, dry stretches a shallow tread flattens the sward without
    # lifting all the turf. Let the two tracks wear at different rates.
    dry = ramp((0.85 * sin(0.26 * x + 0.72 * lane) + 0.65 * cos(0.58 * x - y) + ripple + 0.1) / 1.2)
    wear = 1.0 - 0.64 * dry * (1.0 - water) * ramp((abs(x) - 2.5) / 5.0)
    return max(soil * wear, churn), water
