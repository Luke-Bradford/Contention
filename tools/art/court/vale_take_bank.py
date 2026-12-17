"""Fit the outside of the raised walk to the local grass. Staging only."""

import numpy as np

STEP = 0.12
SOUTH = 527.0
ROWS = 822
COLS = 57


def positions():
    j, i = np.indices((ROWS, COLS))
    y = SOUTH + j * STEP
    offset = 1.81 + i * STEP
    return 503.45 - 0.214 * (y - 573) + offset, y


def bank(grass, street, walk):
    if not (
        grass.shape == street.shape == walk.shape == (ROWS, COLS)
        and all(np.isfinite(a).all() for a in (grass, street))
    ):
        raise ValueError("Street samples")
    # A low tongue below the walkway edge. Vary the fall-off along it.
    # Do not extend the gravel into either worn crossing.
    j, i = np.indices(grass.shape)
    rate = 0.248 + 0.037 * np.sin(0.113 * j) + 0.046 * np.sin(0.056 * j + 0.31 * i)
    top = np.where(walk, street - 0.029, -np.inf)
    # Extend the sampled grade to adjacent bare ground. Shift without wrap.
    for _ in range(16):
        s = np.pad(top, 1, constant_values=-np.inf)
        top = np.maximum(
            top,
            np.maximum.reduce((s[:-2, 1:-1], s[2:, 1:-1], s[1:-1, :-2], s[1:-1, 2:]))
            - rate * STEP,
        )
    top += 0.017 * np.sin(0.47 * i + 0.64 * j) * np.sin(0.23 * j + 1.57)
    top = np.minimum(top, np.where(street > 0, street - 0.024, np.inf))
    edge = np.minimum.reduce((i, j, COLS - 1 - i, ROWS - 1 - j))
    return np.clip(
        top, grass - 0.042, grass + np.clip(edge * 0.12 - 0.042, -0.042, 0.365)
    )


def faces():
    j, i = np.indices((ROWS - 1, COLS - 1))
    a = (i + j * COLS).ravel()
    return np.stack([a, a + 1, a + COLS + 1, a + COLS], axis=-1)
