"""Render packed extinction in the actual perspective and moving Z pass."""

import numpy as np

from aftermath_clock import LANDINGS, LEAD_XYZ
from junction_air import ENERGY
from junction_clock import trace
from shear_air import CUES, LEVELS, WIDTH, DX, DZ, N


def sources(frame):
    for event, strength in zip(trace(), ENERGY, strict=True):
        for i, (key, point) in enumerate(
            (("departure", "from_m"), ("contact", "to_m"))
        ):
            age = frame - event[key]
            if age <= 0 or age >= N - 1 or (i and event["group"] != "armour"):
                continue
            origin = np.array(event[point]) - [0, 0, LEVELS[i]]
            yield CUES[i], age, origin, strength * (1.48 if not i else 1.12)
    # Lift a little chalk from the two scraped areas when the loose lengths
    # reach the pavement. Share the lowest dust layer of the same atlas.
    c, s = np.cos(1.769), np.sin(1.769)
    for f, (x, y, z) in zip(
        LANDINGS, [(-1.16, -3.16, 0.12), (2.38, -2.91, 0.22)], strict=True
    ):
        n = frame - f
        if 0 <= n < 15:
            y, z = (
                y * np.cos(0.012) - z * np.sin(0.012),
                y * np.sin(0.012) + z * np.cos(0.012),
            )
            origin = np.array(LEAD_XYZ) + [x * c - y * s, x * s + y * c, z]
            yield "scuff", 3 + n, origin, 0.68 * (1 - n / 15) ** 2


def billow(plane, z, age):
    """Small-scale wisps in moving 3D coordinates. Preserve layer optical area."""
    # Distort overlapping phase fronts in all three axes. Transport the
    # detail with the plume so it does not swim across the screen on a pan.
    q = age / 24
    y, x = np.indices(plane.shape, dtype="f")
    x = (x - 63.5) * DX - 0.28 * q
    y = (y - 63.5) * DX - 0.76 * q
    z = z - min(1.0, z) * q * 1.07
    a = np.sin(5.2 * x - 3.4 * y + 3.1 * z + 1.18 * q)
    b = np.cos(1.6 * x + 5.6 * y - 3.4 * z + 0.82 * q)
    c = np.sin(10.3 * x + 6.3 * y + 7.4 * z - 1.2 * a + q)
    d = np.sin(8 * y - 8.7 * x + 8.2 * z + 1.81 * b - 0.56 * q)
    u = np.cos(14.6 * x + 10.4 * y - 8 * z + 2.35 * c)
    k = np.clip(1.04 + 0.43 * a + 0.57 * b + 0.55 * c + 0.59 * d + 0.56 * u, 0.06, 2.6)
    out = plane * k * k
    return out * (plane.sum() / max(out.sum(), 1e-10))


def layers(a, far, age, single=False):
    from grit_view import sample, interpolate
    from grit_layout import CUTS

    if far:
        j, i = np.indices((WIDTH, WIDTH), dtype="f")
        # Reconstruct a soft vertical tent from each of the four broad bands.
        # The weights sum to one so that a vertical ray retains the same depth.
        for k, (lo, hi) in enumerate(zip(CUTS[:-1], CUTS[1:], strict=True)):
            if a[k].max() < 0.00035:
                continue
            slab = sample(a[k], i * 0.5 - 0.25, j * 0.5 - 0.25)
            count = hi - lo
            if single:
                yield (lo + hi) / 2, count, slab
                continue
            t = (np.arange(count) + 0.5) / count
            w = 1 - abs(2 * t - 1) * 0.82
            for index, weight in enumerate(w / w.sum()):
                yield lo + index + 0.5, 1, slab * np.float32(weight)
    else:
        n = 3 if age < 22 else 2
        for k, plane in enumerate(interpolate(a, n)):
            if plane.max() > 0.00035:
                yield (k + 0.5) / n, 1 / n, billow(plane, (k + 0.5) * DZ / n, age)


def lit(planes, sun):
    """Accumulate extinction toward the sun and onto the ground below."""
    from grit_view import sample

    if sun[2] <= 0:
        raise ValueError("Sun below horizon")
    slope = sun[:2] * DZ / (DX * sun[2])
    # Allow for both shadow taps even on thick reduced layers.
    top, thickness, _ = planes[-1]
    reach = np.max(abs(slope))
    pad = int(np.ceil(reach * top)) + max(4, int(np.ceil(reach * 0.25 * thickness)) + 1)
    tau = np.zeros((WIDTH + 2 * pad,) * 2, dtype="f")
    sky = np.zeros((WIDTH, WIDTH), dtype="f")
    j, i = np.indices(sky.shape, dtype="f")
    result = []
    last = planes[-1][0]
    for mid, thick, slab in reversed(planes):
        x, y = (last - mid) * slope
        above = sample(sky, i + x, j + y)
        k = slab / sun[2]
        result.append((mid * DZ, thick, slab, np.exp(-0.88 * (above + 0.5 * k))))
        sky = above + k
        # Two shadow taps along the path through the slab.
        for z in (mid - 0.25 * thick, mid + 0.25 * thick):
            u, v = pad - np.rint(slope * z).astype(int)
            tau[v : v + WIDTH, u : u + WIDTH] += 0.5 * k
        last = mid
    return result, tau, pad


def lighting(u, v, altitude, light, wake, age):
    # A brown fringe near ground, cooler reflected sky and a short-lived
    # warm core from the same flash as the coloured light on the plate.
    dust = max(0, 1 - altitude / 0.78)
    sky = np.array([0.034, 0.038, 0.043] if wake else [0.022, 0.021, 0.019], "f")
    sun = np.array([0.31, 0.29, 0.26] if wake else [0.217, 0.189, 0.158], "f")
    tone = sky + sun * (light[..., None] ** 1.36)
    if dust:
        tone = tone * (1 - dust) + dust * (
            np.array([0.047, 0.033, 0.018], "f")
            + light[..., None] * [0.29, 0.222, 0.143]
        )
    if age < 4:
        radius = ((u - 63.5) ** 2 + (v - 63.5) ** 2) * DX**2 + (
            altitude - LEVELS[0 if wake else 1]
        ) ** 2
        tone += (
            np.exp(-1.14 * radius[..., None]) * [1.41, 0.47, 0.073] * (1 - age / 4) ** 3
        )
    return tone


def draw(view, plate, fields, frame, *, single=False):
    from grit_view import sample, sweep
    from grit_field import unpack, unpack_far

    far = view.height == 150 or single
    planes = []
    linear = (plate.astype("f") / 255) ** 2.2
    through = np.ones(plate.shape[:2], dtype="f")
    area = 0
    for cue, age, origin, mass in sources(frame):
        scuff = cue == "scuff"
        grid = (unpack_far if far else unpack)(fields["soot" if scuff else cue][age])
        if scuff:
            grid[1:] = 0
        if grid.max() * mass < 0.001:
            continue
        steps = list(layers(grid * mass, far, age, single))
        if not steps:
            continue
        slabs, tau, pad = lit(steps, view.sun)
        crop = view.crop(origin, tau, 0, pad)
        if crop is not None:
            box, d, u, v = crop
            contact = np.clip(1 - abs(d - view.depth[box]) / 0.8, 0, 1)
            shadow = contact * (1 - np.exp(-sample(tau, u, v)))
            linear[box] *= 1 - 0.58 * shadow[..., None]
        for z, thick, slab, shade in slabs:
            planes.append((origin[2] + z, origin, z, thick, slab, shade, cue, age))

    # Depth order across all active clouds, including their intersections.
    for _, origin, z, thick, slab, shade, cue, age in sorted(
        planes, key=lambda p: p[0]
    ):
        if single:
            slab = sweep(slab, view.eye - origin, thick)
        crop = view.crop(origin, slab, z)
        if crop is None:
            continue
        box, d, u, v = crop
        area += d.size
        step = 1 / (-view.rays[box][..., 2])
        partial = np.clip((view.depth[box] - d) / (thick * DZ * step) + 0.5, 0, 1)
        if far and not single:
            slab = sweep(slab, view.eye - origin, thick)
        alpha = 1 - np.exp(-sample(slab, u, v) * partial * step)
        light = sample(shade, u, v)
        tone = lighting(u, v, z, light, cue == "wake", age if cue != "scuff" else 4)
        linear[box] += alpha[..., None] * (tone - linear[box])
        through[box] *= 1 - alpha

    return np.rint(np.clip(linear, 0, 1) ** (1 / 2.2) * 255).astype("u1"), through, area
