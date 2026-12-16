"""Integrate moving volumes toward the eye, clipping each slice to scene depth."""

from math import cos, sin
from itertools import product

import numpy as np

from deck_fire import WIDTH, HEIGHT
from fire_flow import SETS
from fire_volume import shape
from runoff import ramp
from runoff_stage import clock, contact

CROSS = 0.313  # local y follows the upper plume
INLET_Y = 0.31


def axes(turn):
    return np.array([[cos(turn), sin(turn)], [-sin(turn), cos(turn)]])


def path_pixels(c, centre, kind, size, turn, lift):
    d, h, w = shape(kind)
    unit = 2 * SETS[kind][1] * size
    corners = []
    for x, y, z in product((-0.5, 0.5), (-0.5, 0.5), (0, d)):
        xy = np.array([x * w * unit, y * h * unit + INLET_Y * size]) @ axes(turn)
        corners.append(c.project(centre + np.array([*xy, z * unit * lift]))[:2])
    lo, hi = np.floor(np.min(corners, axis=0)), np.ceil(np.max(corners, axis=0))
    if lo.min() < 0 or hi[0] > WIDTH or hi[1] > HEIGHT:
        raise ValueError("Framing")
    y, x = np.mgrid[int(lo[1]) : int(hi[1]), int(lo[0]) : int(hi[0])]
    rays = contact(c, x, y, np.ones_like(x)) - c.eye
    return (y, x), rays, c.depth[y, x]


def transfer(kind):
    # Extinction and emission per full step. Hot interiors shade toward
    # amber and red at the surface. Faint soot folds over the brightest gas.
    q = np.arange(256, dtype="f") / 255
    haze = ramp(0.035, 0.24, q) * (1 - ramp(0.19, 0.46, q))
    red = ramp(0.14, 0.44, q)
    flame = ramp(0.27, 0.68, q)
    core = ramp(0.45, 0.91, q)
    opacity = 0.049 * haze + 0.16 * red + 0.25 * flame
    rgb = np.array(
        [
            0.016 + 0.97 * red + 1.54 * flame + 1.25 * core,
            0.011 + 0.046 * red + 0.42 * flame + 1.12 * core,
            0.008 + 0.005 * red + 0.029 * flame + 0.41 * core,
        ]
    ).T
    if kind == "skirt":
        opacity *= 0.75
        rgb *= 0.67
    return opacity, rgb


class Rays:
    """Precompute sample locations for a fixed lens or a set of reflected rays."""

    def __init__(self, c, centre, kind, size, turn, road=None, mirror=False, stride=1):
        if stride not in (1, 3, 5):
            raise ValueError("Depth sampling")
        self.kind = kind
        self.mirror = mirror
        self.centre = centre
        self.road = road is not None
        d, h, w = shape(kind)
        lift = 1.28 if kind == "crown" else 1.04
        spacing = 2 * SETS[kind][1] * size
        thickness = spacing * lift
        if mirror:
            if not self.road:
                raise ValueError("Reflections require the wet surface")
            start = c.xy
            rays = c.reflected
            depth = np.full(len(start), np.inf)
            self.region = None
        else:
            self.region, rays, depth = path_pixels(c, centre, kind, size, turn, lift)
            start = c.eye
        if np.any(abs(rays[..., 2]) < 0.1):
            raise ValueError("Grazing ray")
        # Rotate the xy plane once. Vertical samples then need one multiply-add.
        offset = (start - centre)[..., :2] @ axes(turn).T / spacing
        offset += np.array([w * 0.5 - 0.5, h * 0.5 - 0.5 - INLET_Y * size / spacing])
        slopes = rays[..., :2] @ axes(turn).T / spacing
        self.span = depth.shape
        self.steps = []
        levels = range(0, d, stride)
        for first in reversed(levels) if mirror else levels:
            n = min(stride, d - first)
            z = first + n // 2
            level = centre[2] + (first + n * 0.5) * thickness
            dist = (level - start[..., 2]) / rays[..., 2]
            xy = offset + slopes * dist[..., None]
            u, v = xy[..., 0], xy[..., 1]
            valid = (
                (u >= 0)
                & (u < w - 1)
                & (v >= 0)
                & (v < h - 1)
                & ((dist - depth) * abs(rays[..., 2]) < n * thickness * 0.5)
                & (dist > 0)
            )
            take = np.flatnonzero(valid)
            if not take.size:
                continue
            x, y = u[valid], v[valid]
            i, j = x.astype("i"), y.astype("i")
            f = (x - i).astype("f")
            g = (y - j).astype("f")
            base = (z * h + j) * w + i
            # Integrate in back-to-front order. The visible fraction of
            # a straddling sample is shortened at the first solid surface.
            dz = abs(rays[..., 2][valid])
            edge = np.clip(
                n * 0.5 + (depth[valid] - dist[valid]) * dz / thickness, 0.0, n
            )
            length = edge * np.linalg.norm(rays[valid], axis=-1) / dz
            self.steps.append(
                (
                    take,
                    base,
                    f,
                    g,
                    length.astype("f"),
                    z,
                    i.astype("uint8"),
                    j.astype("uint8"),
                )
            )
        self.width = w
        self.opacity, self.rgb = transfer(kind)
        # Cooling fades the high gas first.
        rise = np.arange(d, dtype="f")[:, None, None] / d
        self.height = rise
        self.drop = 1.043 - 0.20 * rise
        if self.road:
            # Project each source column onto the surveyed surface.
            j, i = np.mgrid[:h, :w]
            local = np.stack(
                [
                    (i + 0.5 - w * 0.5) * spacing,
                    (j + 0.5 - h * 0.5) * spacing + INLET_Y * size,
                ],
                axis=-1,
            )
            xy = centre[:2] + local @ axes(turn)
            self.arrival, self.coverage = road(xy)
            self.reach = np.hypot(xy[..., 0] - 502.65, xy[..., 1] - 583.34).astype("f")
            self.drop = 0.93 - 0.28 * rise
        if not self.steps:
            raise ValueError("All samples hidden")

    def field(self, frame, power, t):
        values = (
            frame.astype("f")
            * self.drop
            * ramp(-0.26, 0.24, power - self.height * 0.96)
        )
        if self.road:
            ready = ramp(-0.017, 0.017, clock(t) - self.arrival) * self.coverage
            move = ramp(0.03, 0.61, t - 1.09 - self.reach * 0.63)
            live = ready * move
            # Keep a thin bed glowing under the rising pockets. Only wet
            # receivers can seed the bed. Higher eddies can lean past its edge.
            lip = 1 - ramp(0.005, 0.20, self.height)
            trace = 1 - ramp(0.37, 1.04, self.reach)
            # Empty cells must remain empty for conservative sample limits.
            values += (
                lip * trace * (38 + 27 * ramp(6, 100, values)) * ramp(0, 18, values)
            )
            wider = live
            for _ in range(4):
                padded = np.pad(wider, 1)
                wider = np.maximum.reduce(
                    [
                        wider,
                        padded[1:-1, :-2],
                        padded[1:-1, 2:],
                        padded[:-2, 1:-1],
                        padded[2:, 1:-1],
                    ]
                )
            gain = live + (wider - live) * ramp(0, 0.27, self.height)
            values *= gain * ramp(1.14, 1.61, t)
            values = np.minimum(values, 255)
        return values.ravel()

    def integrate(self, field, bounds=None):
        out = np.zeros((int(np.prod(self.span)), 4), dtype="f")
        w = self.width
        self.samples = 0
        for idx, b, f, g, length, z, x, y in self.steps:
            if bounds is not None:
                u0, v0, u1, v1 = bounds[z]
                if u1 == 0:
                    continue
                live = (x >= u0) & (x < u1) & (y >= v0) & (y < v1)
                idx, b, f, g, length = (a[live] for a in (idx, b, f, g, length))
            self.samples += len(idx)
            v = (1 - g) * ((1 - f) * field[b] + f * field[b + 1]) + g * (
                (1 - f) * field[b + w] + f * field[b + w + 1]
            )
            k = np.minimum(255, np.rint(v)).astype(np.int32)
            a = (1 - np.exp(-length * self.opacity[k]))[:, None]
            value = out[idx] * (1 - a)
            value[:, :3] += self.rgb[k] * a
            value[:, 3:] += a
            out[idx] = value
        return out.reshape((*self.span, 4))

    def blend(self, image, field, amount, bounds=None):
        if self.mirror:
            raise ValueError("Mirror needs surface filtering")
        patch = image[self.region]
        rgba = self.integrate(field, bounds) * amount
        image[self.region] = patch * (1 - rgba[..., 3:]) + rgba[..., :3]
