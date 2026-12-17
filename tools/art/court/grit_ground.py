"""Build a surface deposit around the existing raised lip. Colour only."""

import numpy as np

from grit_field import ease
from grit_layout import CUES, SPAN
from grit_spray import COUNT

EDGE = 512


def deposit(cue, rows):
    if cue not in CUES:
        raise ValueError(cue)
    earth = cue == "verge"
    rng = np.random.default_rng(719 if earth else 734)
    y, x = (np.indices((EDGE, EDGE), dtype="f") + 0.5) * (SPAN / EDGE) - SPAN * 0.5
    r = np.hypot(x, y)
    a = np.arctan2(y, x)

    def noise(count):
        # Smoothly varying patches plus fine grain. Avoid a repeated texture.
        q = rng.normal(size=(count + 1, count + 1)).astype("f")
        u, v = (x / SPAN + 0.5) * count, (y / SPAN + 0.5) * count
        i, j = u.astype(int), v.astype(int)
        fx, fy = ease(u - i), ease(v - j)
        return ((1 - fx) * q[j, i] + fx * q[j, i + 1]) * (1 - fy) + (
            (1 - fx) * q[j + 1, i] + fx * q[j + 1, i + 1]
        ) * fy

    patches = 0.34 * noise(12) + 0.29 * noise(27) + 0.22 * noise(68)
    rough = 0.47 * noise(129) + 0.33 * noise(259) + 0.2 * noise(484)
    radius = 1.48 if earth else 1.14
    # Direction of the settled dust follows that of the grit in the air.
    last = (rows[1:, :, 2] > 0).sum(axis=0)
    first = np.argmax(rows[1:, :, 2] > 0, axis=0) + 1
    ends = rows[last + first - 1, np.arange(COUNT), :2]
    angles = np.arctan2(ends[:, 1], ends[:, 0])
    bearings = np.histogram(
        angles, bins=150, range=(-np.pi, np.pi), weights=rows[0, :, 0]
    )[0]
    plume = sum(
        w * np.roll(bearings, i)
        for i, w in enumerate([0.14, 0.23, 0.36, 0.19, 0.08], -2)
    )
    skew = a + 0.10 * patches + 0.035 * rough
    fan = np.interp(
        skew,
        np.linspace(-np.pi, np.pi, 150, endpoint=False),
        plume / plume.max(),
        period=2 * np.pi,
    )
    run = (r / radius - 0.32 * patches - 0.17 * rough) / (1 + 1.7 * fan)
    outer = ease(((6.6 if earth else 5.9) - r) / 2.57)
    exposed = ease((r / radius - 0.53) / 0.45) * outer
    grit = (
        ease((2.47 - run) / 1.47)
        * exposed
        * np.clip(0.69 + patches + 0.62 * rough, 0, 1)
    )
    dust = (
        ease((3.38 - run) / 2.25)
        * exposed
        * ease((2.55 + patches + rough - r / radius) / 1.35)
    )
    # Individual stains at the predicted last positions. Keep a soft edge
    # around the tile even where a group falls beyond the mark.
    points = np.zeros_like(r)
    for (px, py), size in zip(ends, rows[0, :, 0], strict=True):
        d = size * 2.18
        if d < 0.027:
            continue
        j, i = (int((p / SPAN + 0.5) * EDGE) for p in (py, px))
        region = np.s_[max(j - 7, 0) : j + 8, max(i - 7, 0) : i + 8]
        dist = np.hypot(x[region] - px, y[region] - py)
        points[region] = np.maximum(
            points[region], ease(1.58 - dist / d + 0.41 * rough[region])
        )
    rgb = np.stack([grit, dust, points * outer], axis=-1)
    return np.rint(rgb * 255).astype("u1")


def surface(view, cue, mask):
    p = view.points[CUES.index(cue)]
    box = view.crop(p, np.ones((128, 128)), 0)[0]
    world = view.rays[box] * view.depth[box][..., None] + (view.eye - p)
    x, y = np.moveaxis(
        np.clip((world[..., :2] / SPAN + 0.5) * EDGE - 0.5, 0, EDGE - 1.001), -1, 0
    )
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = (x - ix)[..., None], (y - iy)[..., None]
    if view.height == 150:
        # Match the terrace footprints at the smaller projection.
        mask = mask.astype("f")
        for axis in (0, 1):
            mask = (np.roll(mask, 1, axis) + 2 * mask + np.roll(mask, -1, axis)) * 0.25
    smooth = ((1 - fx) * mask[iy, ix] + fx * mask[iy, ix + 1]) * (1 - fy) + (
        (1 - fx) * mask[iy + 1, ix] + fx * mask[iy + 1, ix + 1]
    ) * fy
    weight = ease((0.39 - np.abs(world[..., 2])) / 0.18)
    xy = smooth * (weight[..., None] / 255)
    return box, xy.astype("f")


def mark(rgb, projection, age, earth):
    if age <= 0:
        return
    box, weights = projection
    dirt, dust, pits = np.moveaxis(weights, -1, 0)
    image = rgb[box]
    # The opacity stays when the cloud clears. All mixes are display-linear.
    settle = ease(min(1, age / 24))
    amount = ease(min(1, age / 8))
    image *= (
        1
        - dirt[..., None]
        * np.array([0.57, 0.74, 0.81] if earth else [0.38, 0.37, 0.36])
        * amount
    )
    tone = np.array([0.094, 0.046, 0.021] if earth else [0.235, 0.203, 0.168])
    image += (tone - image) * dust[..., None] * (0.37 if earth else 0.215) * amount
    image *= 1 - pits[..., None] * settle * (0.71 if earth else 0.44)
