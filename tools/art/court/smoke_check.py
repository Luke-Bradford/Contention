"""Staging only. Sum clipped upper smoke areas, including overlaps."""

import json
from pathlib import Path
import sys
import numpy as np
from deck_draw import Court, smoke_origin, knots, SECONDS, COUNT
from deck_fire import WIDTH, HEIGHT, HERE
from smoke_bounds import SQUARE, project, area, contains
from smoke_stage import packets
from smoke_light import inspect, motion
from smoke_cut import read


def check_near(shapes, near):
    # Enclosure at every interval implies no extra projected area under
    # the same transform and viewport clip, even for a partial trail.
    for i, (wide, small) in enumerate(zip(shapes, near, strict=True)):
        if not contains(wide, small) or not 0 < area(small) < area(wide):
            raise ValueError(f"Mip zero outline did not shrink at row {i}")


def profile(root, h):
    shapes = read(root)
    _, _, rec = inspect(root)
    old = np.asarray(json.loads((HERE / "smoke_bounds.json").read_bytes())["uv"])
    poly = np.asarray(rec["uv"])
    c = Court(root.parent / "Runoff", f"day{h}")
    source = smoke_origin(c.sources.mean(axis=0), c.smoke, True)
    # The close take samples both cells at mip zero. Never use the near
    # outline on the downsampled 150 m film.
    columns = [
        "previous square",
        "previous outline",
        "new square",
        "new outline",
        "new lookup",
    ]
    if h == 40:
        near = read(root, full_res=True)
        check_near(shapes, near)
        columns.append("mip zero only")
    rows = np.zeros((COUNT, 5, len(columns)))
    for i in range(COUNT):
        t = i * SECONDS / COUNT
        prev = list(knots(source, c.right, t, True))
        new = list(packets(source, t, True))
        if len(prev) != len(new):
            raise ValueError("Changed emission count")
        for j, dy in enumerate((-20, -10, 0, 10, 20)):
            shift = np.array([0, dy, 0])
            for p, _, size, _, turn in prev:
                x, y, _, s = c.project(p + shift)
                for col, mesh in enumerate((SQUARE, old)):
                    rows[i, j, col] += project(mesh, x, y, size * s, turn)
            for p, k, f, size, _, turn in new:
                x, y, _, s = c.project(p + shift)
                phase, _ = motion(k, f)
                meshes = [SQUARE, poly, shapes[phase]]
                if h == 40:
                    meshes.append(near[phase])
                for col, mesh in enumerate(meshes, start=2):
                    rows[i, j, col] += project(mesh, x, y, size * s, turn)
    rows *= 100 / (WIDTH * HEIGHT)
    if np.any(rows[:, :, 3:] > rows[:, :, 2:3] + 1e-6) or np.any(
        rows[:, :, 1] > rows[:, :, 0] + 1e-6
    ):
        raise ValueError("Inconsistent outline")
    if h == 40 and np.any(rows[:, :, 5] > rows[:, :, 4] + 1e-6):
        raise ValueError("Mip zero projection grew")
    for n, trial in ((1, rows[:, 2]), (5, rows.sum(axis=1))):
        print(f"{h} m, {n} trails | mean % | p95 %")
        for label, samples in zip(columns, trial.T, strict=True):
            print(f"{label} | {samples.mean():.3f} | {np.percentile(samples, 95):.3f}")


if __name__ == "__main__":
    (arg,) = sys.argv[1:]
    for height in (40, 150):
        profile(Path(arg).resolve(strict=True), height)
