"""Repeat the same two-metre planting positions for the three hedge study states."""

from math import cos, pi, sin
from random import Random


def row(state):
    """Keep every unbroken section identical, including its burial depth."""
    if state not in ("Original", "Standing", "Cut"):
        raise ValueError(state)
    rng = Random(5679)
    for i in range(32):
        x = 2 * i - 31 + rng.uniform(-0.15, 0.15)
        y = 7 + rng.uniform(-0.15, 0.15)
        yaw = rng.choice((0.0, pi))
        upright = 0.87 + 0.19 * cos(x / 4.5)
        scale = (rng.uniform(0.95, 1.05), 1.0 + 0.24 * sin(x * 0.32), upright * rng.uniform(0.94, 1.0))
        kind = 6 if i < 6 else rng.choice((4, 5)) if i >= 22 else rng.randrange(4)
        if state == "Cut" and i in (16, 17, 18):
            # Breach patches sit at cell centres with a slight turn.
            yield f"hedge_cut_{i % 3}", 2 * i - 31, 7.0, 0.0, (1.0, 1.0, 1.0), (i - 17) * 0.097
        else:
            yield f"hedge_{kind}", x, y, 0.04, scale, yaw
