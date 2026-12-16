"""Art-directed grit stream samples shared by the offline view and data export."""

import math
import numpy as np

from street_timing import FPS
from grit_layout import CUES, N, HEIGHT, DZ

COUNT = 1024
FAR = 256


def spray(cue):
    if cue not in CUES:
        raise ValueError(cue)
    earth = cue == "verge"
    rng = np.random.default_rng(4714 if earth else 4916)
    r = rng.uniform
    bunches = 18 if earth else 20
    group = rng.integers(0, bunches, COUNT)
    # Keep every fourth of the population representative at game distance.
    theta = r(0, math.tau, bunches)[group]
    scatter = r(0, 1, COUNT) ** 3
    a = theta + rng.normal(0, 1, COUNT) * (0.029 + 0.45 * scatter)
    d = np.column_stack([np.cos(a), np.sin(a)])
    trail = r(0.1, 1, COUNT) ** 1.28
    high = r(1.1, 5.84 if earth else 2.91, bunches)
    high[::4] *= 0.34
    peaks = high[group] * trail
    stretch = r(1.7, 7.7, bunches)[group] * trail**0.77
    shift = rng.normal(0.0, 0.105, (COUNT, 2)) + d * r(0.18, 0.58, (COUNT, 1))
    start = r(0, 1.9, bunches)[group] + r(0, 0.65, COUNT)
    duration = FPS * np.sqrt(8 * peaks / 9.81)
    # Several brief dark arcs, then thin out to the longer clod trajectories.
    size = (0.006 + 0.044 * r(0, 1, COUNT) ** 4.2) * (1.32 if earth else 1.09)
    tone = r(0.18, 1.47, COUNT) ** 2
    tone[::7] *= 1.7
    rows = np.zeros((N, COUNT, 3), "f")
    rows[0] = np.stack([size, tone, start + duration], axis=-1)
    for f in range(1, N - 1):
        t = np.clip((f - start) / duration, 0, 1)
        pos = rows[f]
        u = (1 - np.exp(-3.71 * t)) / (1 - np.exp(-3.71))
        pos[:, :2] = d * (u * stretch)[:, None] + shift
        pos[:, 2] = 4 * t * (1 - t) * peaks
        pos[(t <= 0) | (t >= 1)] = 0
    if np.max(rows[0, :, 2]) >= N - 1 or rows[1:, :, 2].max() >= HEIGHT * DZ:
        raise ValueError("Incomplete spray")
    return rows


def visible(sample, index, far):
    if type(index) is not int or index not in range(N):
        raise ValueError("Spray age")
    if index == 0:
        return np.empty(0, dtype=int)
    return np.flatnonzero(sample[index, : FAR if far else COUNT, 2] > 0)
