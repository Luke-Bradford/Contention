"""One packed surface study in local metres at the stopped vehicle pose."""

import numpy as np

SPAN = 12
EDGE = 512


def ease(x):
    k = np.clip(x, 0, 1)
    return k * k * (3 - 2 * k)


def scars():
    """Rut, scraped aggregate and carbon. Keep a transparent perimeter."""
    rng = np.random.default_rng(7360)
    j, i = np.indices((EDGE, EDGE), dtype="f")
    x, y = ((v + 0.5) / EDGE - 0.5 for v in (i, j))

    def field(n):
        data = rng.uniform(-1, 1, (n + 1, n + 1))
        u, v = [(c + 0.5) * n for c in (x, y)]
        a, b = u.astype(int), v.astype(int)
        t, r = ease(u - a), ease(v - b)
        return ((1 - t) * data[b, a] + t * data[b, a + 1]) * (1 - r) + (
            (1 - t) * data[b + 1, a] + t * data[b + 1, a + 1]
        ) * r

    fine = rng.uniform(-1, 1, x.shape)
    grain = field(136) * 0.4 + fine * 0.6
    dirt = 0.58 * field(21) + 0.32 * field(64) + 0.34 * grain
    x, y = x * SPAN, y * SPAN
    char = np.hypot((x + 0.49) / 1.41, y + 0.28)
    boundary = 3.76 - char + 1.27 * dirt + 0.32 * grain
    carbon = ease(0.64 + boundary * 0.77) * (0.94 + 0.22 * grain)
    for a, b, c, d in (
        (-3.11, -2.64, 1.06, 0.61),
        (-0.33, -3.21, 1.86, 0.86),
        (1.61, 2.28, 1.02, 1.3),
    ):
        carbon = np.maximum(
            carbon, ease(1.9 - 1.35 * np.hypot((x - a) / c, (y - b) / d) + dirt)
        )
    channel = np.zeros_like(x)
    exposed = channel.copy()
    for side in (-1, 1):
        centre = 1.51 * side + 0.007 * (x + 0.5) ** 2
        dist = y - centre
        inner = ease((0.35 - abs(dist) + dirt * 0.085) * 12)
        rough = np.sin(159 * dist + dirt * 2.4) + np.sin(36 * dist + 0.2 * x)
        length = ease((5.61 + x + dirt * 0.28) * 1.27) * ease((3.24 - x) * 3)
        channel += (
            inner
            * length
            * (0.68 + 0.26 * dirt + 0.14 * grain + 0.13 * rough)
            * (0.54 if side > 0 else 1)
        )
        for k in range(8 if side < 0 else 3):
            line = dist - rng.uniform(-0.29, 0.29)
            run = ease((1.5 - x) * 2) * ease((x + rng.uniform(3.2, 5.45)) * 3)
            exposed += run * ease(1.43 - abs(line) * 42 + grain) * (0.55 + 0.41 * dirt)
    # Chipped edges at pavement contact, broken trails between loose pieces.
    for px, py in (
        (-2.22, -2.37),
        (-1.53, -2.86),
        (-0.7, -3.16),
        (0.38, -3.07),
        (2.38, -2.93),
    ):
        d = np.hypot(x - px, y - py)
        channel += ease(1.3 - d * 1.84 + dirt) * 0.71
        exposed += ease(1 - d * 2 + grain) * 0.58
    for _ in range(92):
        a, b = rng.uniform(-4.1, 3.2), rng.uniform(-3.74, -1.06)
        d = np.hypot((x - a) * rng.uniform(0.5, 1.3), y - b)
        radius = rng.uniform(0.014, 0.078)
        channel += ease(1.43 - d / radius) * 0.9
        exposed += ease(1.06 - d / radius) * 0.92
    fade = ease((SPAN * 0.5 - 0.27 - np.maximum(abs(x), abs(y))) * 2)
    return np.clip(
        np.stack((channel, exposed, carbon), axis=-1) * fade[..., None], 0, 1
    ).astype("f")
