"""Two separate batches of loosened tiles. One mesh per event at rest."""

from pathlib import Path
from random import Random
import sys
import numpy as np
import bpy
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slate_bake import tile_field, PITCH
from street_damage import Chips, BRICK, STONE, PARENT
from street_motion import WIDTH, texture, check
from street_verify import sha
from court_fbx import write_fbx, save_json
from house_clock import FPS

SAMPLES = 40


def panels(second):
    parts = {}

    def collect(i, j):
        return parts.setdefault((i // 4, j // 4), Chips(0))

    tile_field(second, collect=collect)
    if not second:
        # The small stack topples with the first pitch failure.
        for i in range(3):
            c = parts[(-1, i)] = Chips(492 + i)
            c.block(
                (5.202, -4.038, 7.88 + 0.32 * i),
                (0.514, 0.694, 0.325),
                BRICK,
                rough=0.019,
            )
            if i == 2:
                c.block((5.202, -4.038, 8.672), (0.58, 0.74, 0.084), STONE, rough=0.014)
                c.block((5.202, -4.038, 8.817), (0.199, 0.22, 0.244), BRICK, rough=0.02)
    return parts


def flight(piece, key, second):
    # Free fall to a shallow debris bed inside the broken room. The slab is
    # at 2.925 m. Keep every rotated corner above it, including the bounce.
    i, j = key
    r = Random(648 + i * 77 + j * 2 + int(second)).uniform
    pts = np.array(piece.vertices)
    p = pts.mean(axis=0)
    local = pts - p
    normal = -PITCH if i >= 0 else 0
    rot = np.array((r(-0.36, 0.36), normal + r(-0.31, 0.31), r(-0.84, 0.84)))
    if i < 0:
        rot[0] = 1.57 + r(-0.26, 0.26)

    def turn(weight):
        return local @ np.asarray(Euler(tuple(rot * weight)).to_matrix()).T

    floor = r(3.02, 3.24)
    finish = turn(1)
    q = np.array(
        [
            np.clip(p[0] + r(-0.45, 0.45), 4.03, 7.56),
            np.clip(p[1] + r(-0.45, 0.45), -5.66, 1.36),
            floor - finish[:, 2].min(),
        ]
    )
    launch = r(0.01, 0.14) + (0.095 if i < 0 else (8.66 - p[0]) * 0.027)
    dt = ((p[2] - q[2]) / 4.905) ** 0.5
    frames = []
    for k in range(SAMPLES):
        t = max(0, k / FPS - launch)
        a = min(1, t / dt)
        rotated = turn(min(1, a * 1.17))
        centre = p * (1 - a) + q * a
        hop = min(0.145, max(0, t - dt))
        centre[2] = max(
            p[2] - 4.905 * t * t, q[2], floor - rotated[:, 2].min()
        ) + 4.905 * hop * (0.145 - hop)
        frames.append(centre + rotated)
    path = np.asarray(frames, dtype="f")
    if (
        not np.allclose(path[0], pts, atol=1e-6)
        or path[:, :, 2].min() < 2.925
        or not np.array_equal(path[-1], path[-2])
        or abs(path[-1, :, 2].min() - floor) > 0.0001
    ):
        raise ValueError("Unsettled or unsupported tiles")
    return path, round(launch + dt, 5)


def batch(folder, second):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = panels(second)
    model = Chips(0)
    samples = []
    landing = []
    for key, c in parts.items():
        start = len(model.vertices)
        path, when = flight(c, key, second)
        samples.append(path)
        landing.append(when)
        model.vertices.extend(path[-1].tolist())
        model.colors.extend(c.colors)
        model.faces.extend(tuple(start + i for i in f) for f in c.faces)
    tracks = np.concatenate(samples, axis=1)
    stem = "Corner" if second else "Stack"
    ob = model.make(PARENT + "_" + stem + "Drop")
    rows = (len(model.vertices) + WIDTH - 1) // WIDTH
    height = 1 << (rows * SAMPLES - 1).bit_length()
    uv = ob.data.uv_layers.new(name="Motion")
    for loop in ob.data.loops:
        y, x = divmod(loop.vertex_index, WIDTH)
        uv.data[loop.index].uv = ((x + 0.5) / WIDTH, 1 - (y + 0.5) / height)
    name = "T_west_6_" + stem + "Drop.exr"
    values = texture(folder, tracks, table=name, height=height, rows=rows)
    rec = write_fbx(
        ob,
        folder,
        plot="west_6",
        panels=len(parts),
        motion_bounds=[tracks.min((0, 1)).tolist(), tracks.max((0, 1)).tolist()],
    )
    error = check(folder, rec, 0, tracks, values, rows=rows)
    return dict(
        mesh=rec,
        vertices=tracks.shape[1],
        table=name,
        sha256=sha(folder / name),
        size=[WIDTH, height],
        rows_per_sample=rows,
        max_error_m=error,
        land_s=landing,
    )


if __name__ == "__main__":
    (arg,) = sys.argv[sys.argv.index("--") + 1 :]
    dest = Path(arg).resolve()
    dest.mkdir()
    batches = [batch(dest, second) for second in (False, True)]
    save_json(
        dest / "slate_motion.json", dict(fps=FPS, samples=SAMPLES, batches=batches)
    )
    for v in batches:
        print(v["mesh"]["name"], v["vertices"], v["max_error_m"], flush=True)
