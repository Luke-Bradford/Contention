"""Bake airborne material as sparse 3D fields shared by the three camera paths."""

import json
from pathlib import Path
from random import Random
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from armour_motion import HITS, LEAD, FPS, COUNT, travel, HERE
from exchange_timing import SOURCE

# Relative to the graded vehicle assembly. Each volume follows only its own side.
STEP = 0.055
BINS = {
    "target": ((-11.0, -7.5, -0.1), (320, 184, 152)),
    "origin": ((14.0, -6.0, -0.1), (226, 222, 146)),
}
START = HITS[0] - LEAD[0]
TINT = np.array(
    (
        (0.129, 0.114, 0.099),
        (0.206, 0.208, 0.219),
        (0.188, 0.145, 0.084),
        (0.067, 0.061, 0.057),
    ),
    dtype="f",
)


def fields():
    # Periodic multi-scale velocity detail. Interpolate between two independent
    # phases as material travels down the road, retaining temporal coherence.
    r = np.random.default_rng(916)
    axis = np.fft.fftfreq(112)
    x, y, z = np.meshgrid(axis, axis, axis, indexing="ij", sparse=True)
    power = (0.0014 + x * x + y * y + z * z) ** -1.08

    def field():
        a = np.fft.ifftn(np.fft.fftn(r.normal(size=(112,) * 3)) * power).real
        return (a / a.std()).astype("f")

    return [field() for _ in range(5)]


def emitters():
    rng = Random(7112)
    r = rng.uniform
    records = {"origin": [], "target": []}

    def add(side, start, p, velocity, span, life, gain, kind, flat=1.0):
        records[side].append(
            (start, np.array(p), np.array(velocity), span, life, gain, kind, flat)
        )

    xyz = np.array(json.loads((HERE / "armour_parts.json").read_bytes())["contacts"])
    source = np.array(SOURCE) + [1.6, 1.82, 0.01] + [-1.886, 0.117, 2.56]
    for i, (hit, lag, (y, x, z)) in enumerate(zip(HITS, LEAD, xyz, strict=True)):
        strength = (0.24, 0.245, 0.255, 0.66, 1.23)[i]
        contact = np.array([travel(hit) - x, y, z])
        for j in range(5):
            add(
                "origin",
                hit - lag + r(0, 0.49),
                source,
                (-r(0.48, 2.63), r(-0.64, 0.76), r(-0.16, 0.77)),
                r(0.5, 1.49) * (0.43 + strength),
                1.34 + 0.34 * strength,
                0.48 + 0.35 * strength,
                1,
            )
        if i >= 3:
            for j in range(7):
                add(
                    "origin",
                    hit - lag + 2 + r(0, 2),
                    source + [0.23, 0, -2.43],
                    (r(-1.45, 1.67), r(-2.6, 2.9), 0.1),
                    r(0.71, 1.72),
                    1.39,
                    0.57,
                    2,
                    0.32,
                )
        for j in range(3 if i < 3 else 11):
            drift = (
                np.array((r(-1.37, 1.34), r(-1.09, -0.03), r(-0.38, 1.1))) * strength
            )
            add(
                "target",
                hit + r(0, 1.76),
                contact,
                drift,
                r(0.74, 1.68) * strength,
                0.41 + strength * r(0.68, 1.46),
                0.33 + strength * 0.33,
                0 if j % 6 else 1,
            )
        if i >= 3:
            for j in range(11):
                add(
                    "target",
                    hit + 2 + r(0, 3),
                    contact * [1, 1, 0] + [0, 0, 0.12],
                    (r(-2.5, 2.5), r(-2.34, 0.47), r(0.03, 0.26)),
                    r(0.54, 1.2) * strength,
                    1.47,
                    0.72,
                    2,
                    0.36,
                )
    for i in range(52):
        birth = HITS[-1] + 3 + i * 1.55
        add(
            "target",
            birth,
            (travel(birth) + 1.36, -1.83, 1.39),
            (r(-0.24, 0.18), r(-0.46, -0.15), r(0.21, 0.61)),
            r(0.38, 0.91),
            r(1.41, 2.57),
            1.36 - 0.014 * i,
            3,
        )
    return records


def clouds(frame, records):
    for start, p, v, size, life, strength, kind, flat in records:
        age = (frame - start) / FPS
        if not 0 < age < life:
            continue
        u = age / life
        rise = 0.18 if kind == 2 else (1.93 if kind == 3 else 0.91)
        travel = 1 - np.exp(-age * (4.7 if kind != 3 else 2.6))
        centre = p + v * travel + np.array((0.85 * age, -0.24 * age, rise * age))
        widths = (
            size
            * (0.17 + 0.48 * travel + 0.79 * u)
            * np.array([1.31, 1.0, flat * (0.83 + 0.42 * u)])
        )
        yield centre, widths, strength * (1 - u) ** 1.68, kind


def bake(field, side, frame, records):
    import openvdb as vdb

    origin, shape = BINS[side]
    pending = list(clouds(frame, records))
    grids = []
    # Work in the active sub-box. Grid indices remain in the fixed domain.
    if pending:
        limits = [((p - origin) / STEP, 1.69 * r / STEP) for p, r, _, _ in pending]
        lower = np.maximum(
            0, np.floor(np.min([q - r for q, r in limits], axis=0)).astype(int)
        )
        upper = np.minimum(
            shape, np.ceil(np.max([q + r for q, r in limits], axis=0)).astype(int)
        )
        dims = tuple(upper - lower)
        sums = np.zeros(dims, "f")
        colour = np.zeros((*dims, 3), "f")
        # Move the noise with the prevailing wind. Only fetch it once per active area.
        slices = []
        for axis, (start, end) in enumerate(zip(lower, upper, strict=True)):
            delta = (1, 0, 1)[axis] * frame
            slices.append((np.arange(start, end) - delta) % field[0].shape[0])
        warp = [v[np.ix_(*slices)] for v in field]
        grain = warp[3] * np.cos(frame * 0.062) + warp[4] * np.sin(frame * 0.062)
        for (p, r, gain, kind), (q, rad) in zip(pending, limits, strict=True):
            a = np.maximum(lower, np.floor(q - rad).astype(int))
            b = np.minimum(upper, np.ceil(q + rad).astype(int))
            sl = tuple(slice(s, t) for s, t in zip(a - lower, b - lower, strict=True))
            if np.any(b <= a):
                continue
            d = 0.0
            for axis in range(3):
                span = np.arange(a[axis], b[axis], dtype="f")
                delta = (span - float(q[axis])) * (STEP / float(r[axis]))
                views = [1, 1, 1]
                views[axis] = -1
                d = d + (delta.reshape(views) + warp[axis][sl] * 0.162) ** 2
            density = np.clip(1.1 - d + grain[sl] * 0.32, 0, 1) * np.clip(
                1.23 - d, 0, 1
            )
            density *= gain * (1.52 if kind != 3 else 2.1)
            sums[sl] += density
            colour[sl] += density[..., None] * TINT[kind]
        # A soft shadow inside the roll, with brighter thin edges and a dark base.
        z = origin[2] + np.arange(lower[2], upper[2], dtype="f") * STEP
        fade = np.clip(z / 0.12, 0, 1)
        # Keep the last few voxels transparent even on a long gust.
        for axis, (start, stop, limit) in enumerate(
            zip(lower, upper, shape, strict=True)
        ):
            index = np.arange(start, stop, dtype="f")
            dim = [1, 1, 1]
            dim[axis] = -1
            fade = fade * np.clip(
                np.minimum(index, limit - 1 - index) / 8.0, 0.0, 1.0
            ).reshape(dim)
        sums *= fade
        sums[sums < 0.008] = 0.0
        depth = STEP * np.cumsum(sums[:, :, ::-1], axis=2)[:, :, ::-1]
        gain = (0.38 + 1.2 * np.exp(-depth * 0.77)) * np.clip(
            1.0 + grain * 0.18, 0.41, 1.46
        )
        rgb = colour * (gain * fade)[..., None]
        rgb[sums == 0.0] = 0.0
        for grid, name, values in (
            (vdb.FloatGrid(), "density", sums),
            (vdb.Vec3SGrid(), "light", rgb),
        ):
            grid.name = name
            grid.transform = vdb.createLinearTransform(voxelSize=STEP)
            grid.copyFromArray(
                np.ascontiguousarray(values, dtype="f"),
                ijk=tuple(int(v) for v in lower),
            )
            grids.append(grid)
    else:
        for grid, name in ((vdb.FloatGrid(), "density"), (vdb.Vec3SGrid(), "light")):
            grid.name = name
            grid.transform = vdb.createLinearTransform(voxelSize=STEP)
            grids.append(grid)
    return grids


def save(dest, frames):
    import openvdb as vdb

    dest.mkdir(parents=True, exist_ok=False)
    field = fields()
    for side, records in emitters().items():
        for frame in frames or range(START, COUNT):
            if not START <= frame < COUNT:
                raise ValueError(frame)
            grids = bake(field, side, frame, records)
            vdb.write(str(dest / f"{side}_{frame:04}.vdb"), grids)
            if frame % 10 == 0 or frames:
                print(side, frame, grids[0].activeVoxelCount(), flush=True)


if __name__ == "__main__":
    dest, *selected = sys.argv[sys.argv.index("--") + 1 :]
    save(Path(dest).resolve(), list(map(int, selected)))
