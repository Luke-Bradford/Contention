"""Presentation beats after the street take. Frames after 263 compress elapsed time."""

import numpy as np

from junction_clock import COUNT, FPS

END = 21 * FPS
LAST = 480
CAB = (2.65, -1.04, 2.19)
SPILL = (1.93, -2.08, 0.12)
REGIONS = {40: (238, 301, 416, 311), 150: (504, 325, 136, 124)}
STEPS = (0, *range(1, 23))
TIMES = (232, *range(267, 378, 6), 390, 408, 432)
BOWS = np.array([-3.67, -2.67, -1.67, -0.67, 0.33])


def ease(x, a, b):
    v = np.clip((x - a) / (b - a), 0, 1)
    return v * v * (3 - 2 * v)


def heat(f):
    cab = ease(f, 186, 244) * (1 - ease(f, 314, 388))
    road = ease(f, 237, 275) * (1 - ease(f, 298, 362))
    cover = ease(f, COUNT - 6, 304) * (1 - ease(f, 340, 416))
    return np.array([cab, road, cover])


def cloth(v, step):
    """The tear travels from the cab, following slack folds between the hoops."""
    if step not in STEPS or v.ndim != 2 or v.shape[1] != 3 or not np.isfinite(v).all():
        raise ValueError("Invalid curtain")
    p = v.copy()
    x, y, z = v.T
    t = ease(step, 0, 19)
    wave = (
        0.17 * np.sin(5 * x + 6 * y + z)
        + 0.24 * np.cos(4 * y - 6 * z)
        + 0.095 * np.cos(21 * x + 15 * z - 16 * y)
    )
    d = (0.68 - x) + 0.35 * (y + 0.5) ** 2 + 0.93 * (3.27 - z) + wave
    arrival = d - (5.8 * t - 1.15)
    rib = np.min(abs(x[:, None] - BOWS), axis=1)
    free = ease(rib, 0.012, 0.47) * (1 - ease(arrival, 0.06, 1.8)) * ease(step, 0, 6)
    p[:, 2] -= (0.12 + 0.65 * ease(z, 2.23, 3.21)) * free
    p[:, 1] -= y * 0.27 * free
    return p, arrival
