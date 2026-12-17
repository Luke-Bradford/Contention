"""Rows on the eastern pitch of west_6. Local metres, top to eave."""

import numpy as np
from combat_atlas import bilinear, smooth

# Column ranges missing per course. The second break removes additional
# material on the left. Retain the first break, including the right return.
RUNS = (
    (17, 20),
    (14, 20),
    (14, 21),
    (14, 22),
    (12, 22),
    (10, 22),
    (10, 27),
    (10, 28),
    (10, 28),
    (8, 29),
    (8, 31),
    (7, 31),
    (7, 30),
    (7, 30),
    (8, 28),
    (10, 28),
    (10, 28),
    (10, 28),
    (9, 35),
    (8, 37),
)
LEFT = (17, 14, 12, 9, 8, 8, 7, 6, 6, 6, 4, 4, 4, 3, 3, 2, 2, 2, 2, 2)
DX, DY = 5.34 / len(RUNS), 12.68 / 54
RIDGE, END = 10 / 3, -7.34
STATES = ("Pitch", "BrokenBay", "Split", "Exposed")


def limits(row, second):
    if row not in range(len(RUNS)):
        raise ValueError("Unknown roof row")
    a, b = RUNS[row]
    return (LEFT[row] if second else a), b


def distance(row, col, second):
    """Zero on a newly exposed tooth. Negative over the open room."""
    a, b = limits(row, second)
    return max(a - col - 1, col - b)


def level(x, y):
    # Sag measured between the gables and at the middle of the eaves.
    return (
        8.92
        - 0.563 * (x - RIDGE)
        - 0.105 * np.maximum(0, 1 - ((y + 1.25) / 6.12) ** 2) ** 1.75
    )


def coordinates(centres, points, normals):
    """One projection per face. Do not cull by face centre at the sill."""
    cx, _, _ = centres.T
    x, y, z = points.T
    plan = np.abs(normals[:, 2]) > 0.52
    gable = (np.abs(normals[:, 1]) > 0.83) & (centres[:, 1] < -6.38)
    # Unwrap the short return around the corner to avoid a horizontal stripe.
    across = y + np.where(gable & ~plan, np.minimum(0, x - 8.33), 0)
    u = np.clip((across + 8) / 14, 0, 1)
    v = np.where(plan, 0.5 + np.clip(x, 0, 10.5) / 21, np.clip(z, 0, 10.5) / 21)
    uv = np.stack([u, v], axis=1)
    uv[cx < 2.7] = (0.002, 0.002)
    return uv


def atlas(second):
    """RGB8. Brick dust at failure, soot and pale ash only after a fire."""
    v, u = (np.indices((512, 512), dtype="f") + 0.5) / 512
    plan = v < 0.5
    h = ((1 - v) % 0.5) * 21
    y = u * 14 - 8

    def grain(seed, scales):
        rng = np.random.default_rng(seed)
        noise = np.zeros_like(y)
        for n, amp in scales:
            noise += amp * bilinear(
                rng.standard_normal((n + 1, n + 1)).astype("f"), u * n, v * n
            )
        return noise

    coarse = grain(916, [(11, 0.46), (29, 0.39), (75, 0.22)])
    fine = grain(983, [(123, 0.21), (211, 0.15), (400, 0.14)])
    r = np.clip(((h - RIDGE) / DX).astype(int), 0, len(RUNS) - 1)
    lo = END + DY * np.asarray(LEFT if second else [a for a, _ in RUNS])[r]
    hi = END + DY * np.asarray([b for _, b in RUNS])[r]
    roof = np.maximum.reduce([lo - y, y - hi, RIDGE + 0.24 - h, h - 8.8])
    jamb = np.maximum.reduce(
        [(-6.35 if second else -4.5) - y, y + 0.48, 2.99 - h, h - 5.95]
    )
    rim = np.where(plan, roof, jamb)
    dust = np.clip(0.67 + 0.5 * coarse + 0.43 * fine, 0.03, 1) * (
        1 - smooth(0.02, 1.13, rim - 0.33 * coarse - 0.29 * fine)
    )
    # Broken plaster stays concentrated around the torn return and sill.
    dust *= 0.19 + 0.81 * smooth(-0.77, -0.12, rim + fine * 0.17)
    # Airborne soot fans towards the ridge. Rain and deposits run downhill
    # in narrow streaks below the torn sill.
    bands = np.interp(u, np.linspace(0, 1, 256), np.random.default_rng(717).random(256))
    rise = smooth(2.4, 5.6, h)
    reach = np.where(plan, 1.6 + 0.58 * (8.3 - h), 0.6 + rise * 1.79)
    side = np.where(plan, -3.37 + 0.19 * (6 - h), -4.22 + 0.21 * (h - 3))
    fade = np.where(plan, smooth(2.6, 4.46, h), smooth(1.4, 3.67, h + bands * 0.95))
    weather = coarse * 0.67 + fine * 0.33 + (bands - 0.5) * 0.53
    smoke = (1 - smooth(0.3, 3.4, abs(y - side) - reach + weather)) * fade
    smoke *= 1 - smooth(0.08, 2.65, rim + weather * 0.59)
    ash = smoke * np.clip((weather + 0.19) * 1.17, 0, 1) * (0.45 + 0.55 * rise)
    edge = smooth(0.03, 0.41, np.minimum.reduce([h, 10.5 - h, 14 * u, 14 * (1 - u)]))
    return (
        np.rint(255 * np.stack([dust, smoke, ash], axis=2) * edge[..., None])
        .clip(0, 255)
        .astype(np.uint8)
    )
