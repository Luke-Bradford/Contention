"""Cosmetic damage of the existing three upper trim panels on the Vale lead."""

import numpy as np

from aftermath_scars import ease
from mobility import CONTACT

SIDE = 512
SPAN = 8
IDS = tuple(i + j for i in (12742, 12754, 12766) for j in range(8))
RATES = (51, 85, 29)
LAST = CONTACT + 14


def folded(trim, frame):
    """Bend each section around its own inside top edge, with a brief rebound."""
    if trim.shape != (24, 3) or not np.isfinite(trim).all():
        raise ValueError("Unexpected trim")
    if frame <= CONTACT:
        return trim.copy()
    age = min(frame, LAST) - CONTACT
    out = trim.copy()
    for index, degrees in enumerate(RATES):
        a = out[8 * index : 8 * index + 8]
        pivot = a[3].copy()
        u = a[2] - pivot
        length = np.linalg.norm(u)
        if not 0.55 < length < 0.85 or not abs(u[2]) < 0.005:
            raise ValueError("Changed fold axis")
        u /= length
        t = max(0, age - (1, 0, 2)[index] * 0.53)
        # Short deformation, then an underdamped oscillation. The inner
        # edge stays in place even as the body rocks and settles.
        arc = ease(t / 3.45) * (
            1
            + 0.33
            * np.sin(t * 1.27 - 2.1)
            * np.exp(-0.24 * t)
            * ease((LAST - frame) / 4)
        )
        angle = -np.deg2rad(degrees) * arc
        delta = a - pivot
        parallel = (delta @ u)[:, None] * u
        a[:] = (
            pivot
            + parallel
            + np.cos(angle) * (delta - parallel)
            + np.sin(angle) * np.cross(u, delta)
        )
    return out


def coat():
    """Local projection covering paint loss, lifted edges and carbon dust."""
    r = np.random.default_rng(514)
    j, i = np.indices((SIDE, SIDE), dtype="f")
    u, v = (i + 0.5) / SIDE, (j + 0.5) / SIDE

    def noise(n):
        cells = r.uniform(-1, 1, (n + 1, n + 1))
        x, y = n * u, n * v
        a, b = x.astype(int), y.astype(int)
        s, t = ease(x - a), ease(y - b)
        return ((1 - s) * cells[b, a] + s * cells[b, a + 1]) * (1 - t) + (
            (1 - s) * cells[b + 1, a] + s * cells[b + 1, a + 1]
        ) * t

    x = (u - 0.5) * SPAN - 1.3
    y = (v - 0.5) * SPAN + 1.31
    d = np.hypot(x, y)
    roll = noise(11) * 0.18 + noise(27) * 0.155 + noise(48) * 0.104 + noise(107) * 0.076
    grain = noise(230) * 0.54 + r.uniform(-0.55, 0.55, d.shape)
    theta = np.arctan2(y + 0.24, x - 0.11)
    lines = np.cos(theta * 31 + 1.34 * roll + 0.51 * x) + 0.39 * np.sin(
        theta * 76 + 2 * roll
    )
    # Ragged fan up the shoulder and across the upper surface.
    stain = (
        np.hypot((x + 0.29) / 1.1, (y - 0.24) / 1.23)
        + roll
        + 0.075 * lines
        + 0.12 * grain
    )
    carbon = ease((1.61 - stain) * 1.32) * (1 - 0.12 * grain)
    dust = (
        ease((2.04 - stain) * 1.61) * ease((stain - 0.79) * 1.86) * (0.72 + grain * 0.6)
    )
    metal = ease(1.7 - d) * ease((lines + 0.75 * grain + 1.5 * roll - 1.09) * 3.6)
    # Recesses retain more dark pigment than the freshly uncovered edges.
    rim = ease((0.044 - np.abs(0.835 * x + 0.55 * y + roll * 0.26)) * 47) * ease(
        1.51 - d
    )
    bright = np.maximum(metal * 0.76, rim) * ease(0.46 + grain + 1.1 * noise(84))
    fade = ease((0.49 - np.maximum(abs(u - 0.5), abs(v - 0.5))) * 14)
    return np.clip(
        np.stack([carbon, dust, bright], axis=-1) * fade[:, :, None], 0, 1
    ).astype("f")
