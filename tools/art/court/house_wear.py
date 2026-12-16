"""Packing and sampling the permanent soot and intermediate heat on west_6."""

import numpy as np
from combat_atlas import bilinear, smooth

SIZE = 512


def coordinates(centres, points, normals):
    """Bottom-origin UVs. Keep every individual face within one projection."""
    x, y, z = centres.T
    left = (x < 2.7) | (z < 2.4) | (y > 4.5)
    # Plan view of the broken roof and room floor in the upper half, upright
    # view of brick, exposed timber and the render in the lower half.
    plan = (np.abs(normals[:, 2]) > 0.52) | (z > 6.05)
    px, py, pz = points.T
    v = np.where(plan, 0.5 + px / 21, pz / 21)
    uv = np.stack([np.clip((py + 8) / 14, 0, 1), v], axis=1)
    uv[left] = (0.002, 0.002)
    return uv


def texture():
    rows, cols = np.indices((SIZE, SIZE), dtype="f")
    u, v = (cols + 0.5) / SIZE, 1 - (rows + 0.5) / SIZE
    y = u * 14 - 8
    h = (v % 0.5) * 21
    rng = np.random.default_rng(714)
    noise = np.zeros_like(u)
    for n, amt in [
        (9, 0.61),
        (23, 0.27),
        (53, 0.18),
        (122, 0.117),
        (221, 0.062),
        (436, 0.049),
    ]:
        tex = rng.normal(0, 0.54, (n + 1, n + 1)).astype("f")
        noise += bilinear(tex, u * n, v * n) * amt

    def spot(y0, h0, sy, sh):
        return ((y - y0) / sy) ** 2 + ((h - h0) / sh) ** 2

    # Place the hottest patch at the corner where the rafters meet the gap.
    overhead = np.minimum(spot(-3.08, 5.68, 4.1, 3.36), spot(-4.62, 7.39, 2.38, 1.84))
    upright = np.minimum(spot(-3.63, 5.81, 3.14, 2.74), spot(-5.12, 4.78, 1.84, 1.68))
    dist = np.sqrt(np.where(v > 0.5, overhead, upright)) + 0.27 * noise
    feather = smooth(0.1, 1.2, np.minimum.reduce([h, 10.5 - h, 14 * u, 14 * (1 - u)]))
    feather *= np.where(v > 0.5, 1, smooth(2.63, 3.42, h))
    soot = (1 - smooth(0.56, 1.25, dist)) * feather
    char = (1 - smooth(0.49, 0.9, dist + 0.09 * noise)) * feather
    ash = (
        (1 - smooth(0.09, 0.32, abs(dist - 0.9)))
        * np.clip(0.21 + noise * 0.78, 0, 1)
        * feather
    )
    return (
        np.rint(255 * np.stack([soot, char, ash, np.maximum(ash, soot)], 2))
        .clip(0, 255)
        .astype(np.uint8)
    )
