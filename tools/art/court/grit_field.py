"""Two bounded density fields for the Vale street study. Local art metres."""

import math
import numpy as np

from street_timing import FPS

from grit_layout import WIDTH, HEIGHT, N, TILE, CUES, DX, DZ, WIND, CUTS, FAR_WIDTH
from grit_spray import spray


def ease(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def blocks(points, mass):
    # Scatter to eight cells to keep thin moving trails from snapping between
    # layers. The first layer also contains dust brushing the surface.
    scale = np.array([DX, DX, DZ])
    p = points / scale + [WIDTH / 2 - 0.5, WIDTH / 2 - 0.5, -0.5]
    p[:, 2] = np.maximum(p[:, 2], 0)
    i = np.floor(p).astype("i")
    if np.any(i < 0) or np.any(i >= [WIDTH - 1, WIDTH - 1, HEIGHT - 1]):
        raise ValueError("Particle outside domain")
    delta = p - i
    stride = np.array([1, WIDTH, WIDTH * WIDTH], dtype="i")
    base = i @ stride
    out = np.zeros(WIDTH * WIDTH * HEIGHT)
    for k in range(8):
        offset = (k >> np.arange(3)) & 1
        w = np.where(offset[None, :], delta, 1 - delta)
        out += np.bincount(
            base + int(stride @ offset),
            weights=mass * w[:, 0] * w[:, 1] * w[:, 2],
            minlength=len(out),
        )
    return out.reshape(HEIGHT, WIDTH, WIDTH).astype("f")


def unpack(tile):
    if tile.shape != (TILE, TILE, 4) or tile.dtype != np.uint8:
        raise ValueError("Expected a packed density tile")
    data = (
        tile.reshape(2, WIDTH, 2, WIDTH, 4)
        .transpose(0, 2, 4, 1, 3)
        .reshape(HEIGHT, WIDTH, WIDTH)
    )
    return (data.astype("f") / 255) ** 2 * 4


def validate(grid):
    if (
        grid.shape != (HEIGHT, WIDTH, WIDTH)
        or not np.isfinite(grid).all()
        or grid.min() < 0
    ):
        raise ValueError("Invalid density")


def pack(grid):
    validate(grid)
    a = np.rint(np.sqrt(np.minimum(grid, 4) * 0.25) * 255).astype("u1")
    return (
        a.reshape(2, 2, 4, WIDTH, WIDTH).transpose(0, 3, 1, 4, 2).reshape(TILE, TILE, 4)
    )


def reduce(grid):
    # Each channel is optical depth through a band. Average horizontal
    # neighbours and sum vertically to preserve integrated extinction.
    parts = []
    for i, j in zip(CUTS[:-1], CUTS[1:], strict=True):
        part = grid[i:j].sum(axis=0)
        parts.append(part.reshape(FAR_WIDTH, 2, FAR_WIDTH, 2).mean(axis=(1, 3)))
    return np.stack(parts, axis=-1)


def pack_far(grid):
    validate(grid)
    a = reduce(grid)
    return np.rint(np.sqrt(np.minimum(a, 8) / 8) * 255).astype("u1")


def unpack_far(tile):
    if tile.shape != (FAR_WIDTH, FAR_WIDTH, 4) or tile.dtype != np.uint8:
        raise ValueError("Expected a four-band tile")
    return ((tile.astype("f") / 255) ** 2 * 8).transpose(2, 0, 1)


def knots(rng, n, width):
    # Clusters at several scales travel together for the whole take.
    def repeat(count):
        rows = rng.normal(size=(count, 3))
        return rows[rng.integers(count, size=n)]

    return width * (
        repeat(29) * 0.62
        + repeat(190) * 0.55
        + repeat(670) * 0.38
        + rng.normal(size=(n, 3)) * 0.28
    )


class Field:
    def __init__(self, cue):
        if cue not in CUES:
            raise ValueError(cue)
        self.earth = cue == "verge"
        rng = np.random.default_rng(916 if self.earth else 975)
        # Long, narrow fingers with distinct speeds and directions. Coarser
        # soil returns early. The remaining fine cloud drifts with the wind.
        groups = 21 if self.earth else 17
        count = groups * 1700
        idx = np.repeat(np.arange(groups), 1700)
        theta = rng.uniform(0, math.tau, groups)
        angle = theta[idx] + rng.normal(0, 0.024, count)
        distance = rng.uniform(2.6, 6.3, groups)
        height = rng.uniform(1.0, 5.65 if self.earth else 3.0, groups)
        height[::5] *= 0.23
        height[2:5] = [4.3, 5.2, 3.6] if self.earth else [2.0, 1.2, 1.7]
        reach = rng.uniform(0.14, 1, count) ** 0.8
        size = rng.uniform(0.43, 1.29, groups)[idx]
        self.arm = (
            np.stack(
                [
                    np.cos(angle) * distance[idx],
                    np.sin(angle) * distance[idx],
                    height[idx],
                ],
                axis=1,
            )
            * reach[:, None]
        )
        self.arm += knots(rng, count, 0.10)
        # Clumps interrupt the stream along its length. Carry the pattern
        # with the particles so that it stays coherent across frames.
        drift = rng.uniform(0, math.tau, (groups, 4))[idx]
        phase = reach[:, None] * [18, 31, 51, 89] + drift
        self.arm[:, 0] += 0.062 * np.sin(phase[:, 0]) + 0.029 * np.sin(phase[:, 2])
        self.arm[:, 1] += 0.058 * np.sin(phase[:, 1]) + 0.034 * np.cos(phase[:, 3])
        self.delay = rng.uniform(0, 0.074, groups)[idx] + rng.uniform(0, 0.025, count)
        self.sink = rng.uniform(3.2, 7.9, groups)[idx] * rng.uniform(0.88, 1.12, count)
        self.mass = (
            size
            * (1.5 - reach)
            * rng.uniform(0.42, 1.54, count)
            * np.maximum(0.018, 0.78 + 0.61 * np.cos(phase).sum(axis=1))
        )
        self.scatter = knots(rng, count, 0.32)
        # Skimming haze moves farther across the hard surface.
        n = 47000
        a = rng.uniform(0, math.tau, n)
        radius = (1.0 + 0.09 * np.sin(5 * a) + 0.05 * np.cos(12 * a)) * (
            1 - rng.random(n) ** 2 * 0.72
        )
        h = rng.random(n) ** 2
        span = 4.5 if self.earth else 6.0
        self.skirt = np.stack(
            [span * radius * np.cos(a), span * radius * np.sin(a), 0.13 + h * 0.61],
            axis=1,
        )
        self.skirt += knots(rng, n, 0.16)
        self.rim = (1.1 - h * 0.7) * (
            0.8 + 0.27 * np.sin(7 * a) + 0.14 * np.cos(18 * a)
        )
        # Rising fine material, mixed with wider wisps on the windward edge.
        self.core = knots(rng, 64000, 1)
        self.eddy = knots(rng, len(self.core), 0.57)
        self.tone = rng.uniform(0.58, 1.42, len(self.core))
        self.samples = spray(cue)
        self.haze = knots(rng, len(self.samples[0]) * 15, 0.072)
        self.noise = rng.normal(size=(HEIGHT, WIDTH, WIDTH)).astype("f")

    def density(self, frame):
        if type(frame) is not int or not 0 <= frame < N:
            raise ValueError("Invalid age")
        t = frame / FPS
        earth = self.earth
        # Animate the leading pass and the falling trails separately.
        u = np.maximum(0, t - self.delay)
        travel = 1 - np.exp(-u * 6.3)
        streak = self.arm * travel[:, None] + self.scatter * (u**1.4)[:, None]
        streak[:, 2] -= self.sink * u * u
        fall = ease(streak[:, 2] / 0.24) * ease(u / 0.075) * ease((1.38 - u) / 0.67)
        density = self.mass * (0.076 if earth else 0.037) * fall
        skirt = self.skirt * (1 - np.exp(-6.5 * t))
        skirt[:, 2] = np.maximum(0.065, skirt[:, 2] * (1 + 0.45 * t))
        rim = self.rim * (0.012 if earth else 0.030) * ease((1.55 - t) / 1.27)
        f = 1 - math.exp(-t * 2.6)
        turn = t * 1.36
        bend = self.eddy * math.sin(turn) + np.roll(self.eddy, 1, axis=1) * math.cos(
            turn
        )
        width = 0.23 + f * (1.1 if earth else 1.56) + t * 0.36
        high = 0.23 + f * (1.3 if earth else 0.72)
        centre = self.core * np.array([width, width, high]) + bend * (0.31 + 0.67 * f)
        centre[:, 2] += 0.18 + f * (1.72 if earth else 0.86) + t * 0.28
        centre[:, 2] = np.maximum(0.06, centre[:, 2])
        fine = (
            self.tone
            * (0.009 if earth else 0.008)
            * math.exp(-t * 0.76)
            * (0.41 + 0.59 * ease(t / 0.60))
        )
        # Leave broken wakes behind the largest moving fragments.
        ages = np.clip(frame - np.arange(5), 1, N - 1)
        bunch = self.samples[ages].reshape(-1, 3)
        tails = bunch.repeat(3, axis=0) + self.haze * (0.68 + t)
        tails *= np.linspace(0.9, 1.04, 3)[np.arange(len(tails)) % 3, None]
        strength = np.tile(self.samples[0, :, 0], 5) * np.repeat(
            np.linspace(1, 0.2, 5), len(self.samples[0])
        )
        wisps = (
            (strength * (bunch[:, 2] > 0.09)).repeat(3)
            * ease(t / 0.15)
            * ease((1.48 - t) / 1.15)
            * (7.4 if earth else 2.1)
        )
        pos = np.concatenate(
            [
                streak + WIND * t * 0.22,
                skirt + WIND * t * 0.47,
                centre + WIND * t,
                tails,
            ]
        )
        weight = (
            np.concatenate([density, rim, fine, wisps])
            * ease(t / 0.104)
            * ease(((N - 1) / FPS - t) / 0.98)
        )
        # Feather well before the volume boundary, including the top.
        dist = np.max(np.abs(pos[:, :2]), axis=1)
        weight *= ease((7.42 - dist) / 1.46) * ease((6.48 - pos[:, 2]) / 1.34)
        live = weight > 0
        g = blocks(pos[live], weight[live])
        for axis in (1, 2):
            g = 0.66 * g + 0.17 * (np.roll(g, 1, axis) + np.roll(g, -1, axis))
        # Advect finer variations downwind, in the volume before shading.
        y = t * WIND[1] / DX
        j = int(y)
        noise = np.roll(self.noise, j, axis=1) * (1 - y + j) + np.roll(
            self.noise, j + 1, axis=1
        ) * (y - j)
        for axis in (1, 2):
            noise = noise * 0.77 + 0.32 * (
                np.roll(noise, 1, axis) + np.roll(noise, -1, axis)
            )
        return g * np.clip(0.85 + 1.18 * noise, 0.005, 2.8)
