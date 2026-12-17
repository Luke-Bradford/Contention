"""Wind-carried cosmetic smoke and surface dust for a three-second art cut."""

import numpy as np

from aftermath_scars import ease
from junction_clock import FPS

CUES = ("wake", "soot")
N = 64
LEVELS = (2.56, 1.25)
DX = 0.125
DZ = 0.45
WIDTH = 128
HEIGHT = 16
WIND = np.array([0.36, 0.91, 0.0])
# Flow phases are anchored in space. Each transverse mode has zero divergence.
WAVES = np.array(
    [
        [1.8, 1.1, 0.85],
        [0.54, -1.4, 2.2],
        [2.1, 0.67, -1.7],
        [-5.4, 0.6, 3.3],
        [4.6, 3.9, 1.9],
        [8.3, -5.2, 0.24],
        [1.2, 11, 9],
        [17.4, 0.3, -8.1],
    ]
)
AXES = np.cross(WAVES, np.roll(WAVES, 1, axis=1) + [0.4, -1.3, 2.7])
AXES /= np.linalg.norm(AXES, axis=1, keepdims=True)
AXES *= np.array([0.61, 0.57, 0.53, 0.39, 0.34, 0.3, 0.29, 0.18])[:, None]
RATES = np.array([1.3, -1.7, 0.9, 2.5, -1.8, 3.5, 4.6, -5.4])


def seeds(cue, n=22400):
    """Several scales of rolling eddies, a thin late thread and a low dust skirt."""
    if cue not in CUES:
        raise ValueError("Unknown cloud")
    smoke = cue == "wake"
    rng = np.random.default_rng(6910 if smoke else 1748)
    q = rng.random(n)
    base = q < (0.26 if smoke else 0.31)
    tail = q > (0.93 if smoke else 0.82)
    phase = rng.integers(0, 53, n)
    bunch = rng.normal(size=(53, 3))[phase]
    rough = rng.normal(size=(n, 3))
    arc = np.arctan2(bunch[:, 1], bunch[:, 0])
    birth = rng.uniform(0, 1.4, n) + base * 1.83
    birth[tail] = rng.uniform(3, 15 if smoke else 42, tail.sum())
    p = 0.089 * bunch + 0.069 * rough
    p[:, 2] += LEVELS[CUES.index(cue)]
    p[base, :2] = (
        np.column_stack((np.cos(arc[base]), np.sin(arc[base])))
        * (0.55 if smoke else 0.26)
        + 0.165 * rough[base, :2]
    )
    p[base, 2] = rng.uniform(0.08, 0.24, base.sum())
    if not smoke:
        # The wisp stays with the moving blemish until the vehicle stops.
        u = np.minimum(1.0, birth[tail] / 20)
        p[tail] += np.column_stack(
            (-0.24 * (2 * u - u * u), 1.29 * (2 * u - u * u), np.zeros_like(u))
        )
    v = bunch * [2.91, 2.01, 1.72] + rough * [1.49, 1.45, 0.92]
    if smoke:
        v += [-2.3, 0.2, 0.1]
    else:
        v += [1.85, 1.68, 2.09]
    v[base] = np.column_stack(
        (np.cos(arc[base]), np.sin(arc[base]), np.full(base.sum(), 0.041))
    ) * rng.uniform(1.5, 6.7, (base.sum(), 1)) + rough[base] * [0.71, 0.68, 0.11]
    v[tail] = rough[tail] * [0.51, 0.43, 0.29] + [0.22, 0.61, 1.03]
    # Relative weight in optical area. Dust and the late wisp disperse
    # independently of the first dense roll.
    weight = np.where(
        base,
        2.65 if smoke else 2.06,
        np.where(tail, 1.6 if smoke else 3.3, 4.75 if smoke else 4.15),
    )
    life = rng.uniform(1.35, 2.38, n)
    life[base] *= 0.56
    life[tail] *= 0.84
    return p, v, birth, weight / (n * DX * DX), base, tail, life


def field(points, opacity):
    """Trilinear mass scatter. Keep soft margins on all sides and above."""
    p = points / [DX, DX, DZ] + [63.5, 63.5, -0.5]
    w = (
        opacity
        * ease((61.8 - np.max(abs(p[:, :2] - 63.5), axis=1)) / 6)
        * ease((13.96 - p[:, 2]) / 2)
    )
    p = np.clip(p, [0.0, 0.0, 0.0], [126.99, 126.99, 13.99])
    ijk = np.floor(p).astype(np.int32)
    rest = p - ijk
    stride = np.array([1, WIDTH, WIDTH * WIDTH])
    start = ijk @ stride
    data = np.zeros(WIDTH * WIDTH * HEIGHT, dtype="f")
    for k in range(8):
        delta = (k >> np.arange(3)) & 1
        factors = np.where(delta, rest, 1 - rest)
        np.add.at(
            data,
            start + delta @ stride,
            w * factors[:, 0] * factors[:, 1] * factors[:, 2],
        )
    a = data.reshape(HEIGHT, WIDTH, WIDTH)
    for axis in (1, 2):
        a = (2 * a + np.roll(a, 1, axis) + np.roll(a, -1, axis)) * 0.25
    # A short optical path should retain a dark core without hard saturation.
    return 3.78 * np.tanh(a / 3.78)


def solve(cue):
    p, v, start, mass, base, tail, life = seeds(cue)
    rng = np.random.default_rng(196 + int(cue == "soot"))
    offset = rng.uniform(-np.pi, np.pi, len(WAVES))
    drag = np.exp(-np.where(base, 3.8, 5.7) / FPS)
    rising = np.where(base, 0.09, np.where(tail, 1.86, 0.98 if cue == "wake" else 1.62))
    for frame in range(N):
        age = (frame - start) / FPS
        alive = (age > 0) & (age < life)
        time = frame / FPS
        cloud = p[alive]
        carried = cloud - WIND * time * 0.59
        phase = carried @ WAVES.T + RATES * time + offset
        swirl = np.sin(phase) @ AXES
        swirl[base[alive], 2] *= 0.095
        wind = (0.41 + 0.68 * ease(cloud[:, 2] / 3.2))[:, None] * WIND
        rise = rising[alive]
        flow = swirl + wind
        flow[:, 2] += rise
        d = drag[alive, None]
        v[alive] = v[alive] * d + flow * (1 - d)
        cloud += v[alive] * np.minimum(age[alive, None], 1 / FPS)
        cloud[:, 2] = np.maximum(cloud[:, 2], 0.045)
        p[alive] = cloud
        opacity = (
            mass[alive]
            * (1 - age[alive] / life[alive]) ** 1.49
            * ease((N - 1 - frame) / 11)
        )
        yield field(cloud, opacity)
