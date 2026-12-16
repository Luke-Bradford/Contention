"""Bake alternative in-room views and the roof vent for the #916 engine test.

All positions are in west_6 art metres. Read the private caches, never open UE.
"""

import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_atlas import (
    N,
    X,
    Y,
    bilinear,
    optical_depth,
    png,
    project,
    smooth,
    turbulence,
)
from house_clock import COUNT, FPS, PLUME, ROOM
from house_verify import verify
from street_verify import sha

FRAMES = 64
OVERLAP = 16
# Right vector +Y. For the downward view, the far edge of the room is up.
LAYERS = {
    "room_window": ((6.99, -3.50, 2.65), 6.6, (0, 0, 1)),
    "room_overhead": ((9.32, -3.50, 3.76), 6.6, (-1, 0, 0)),
    "roof_plume": ((6.44, -2.93, 6.84), 15.6, (0, 0, 1)),
}
MARGIN = smooth(6, 18, np.minimum.reduce([X, Y, N - 1 - X, N - 1 - Y]))


def sources(i):
    if not 0 <= i < FRAMES:
        raise ValueError(i)
    tail = smooth(FRAMES - OVERLAP, FRAMES - 1, i)
    frame = COUNT - FRAMES + i
    if tail < 1:
        yield frame, 1 - tail
    if tail > 0:
        yield frame - FRAMES, tail


def grid(path, f, channel, column):
    import openvdb

    origin, size, step, start = PLUME if column else ROOM
    file = (
        path
        / ("Plume" if column else "Room")
        / "data"
        / f"fluid_data_{f - start + 1:04}.vdb"
    )
    g = openvdb.read(str(file), channel)
    if not np.allclose(g.transform.voxelSize(), step):
        raise ValueError(file)
    arr = np.zeros(tuple(np.rint(np.array(size) / step).astype(int)), "f")
    g.copyToArray(arr)
    if not np.isfinite(arr).all() or arr.min() < 0 or arr.max() <= 0:
        raise ValueError((file, channel))
    return arr


def frame(path, name, f):
    col = name == "roof_plume"
    down = name == "room_overhead"
    origin, _, step, _ = PLUME if col else ROOM
    pivot, span, up = LAYERS[name]
    smoke = grid(path, f, "density", col)

    # Solve the upright view along -X. Looking down, the direction is -Z
    # and the vertical coordinate of the same image increases along -X.
    def orient(a):
        return (
            a[::-1, :, ::-1].transpose(1, 2, 0) if down else a[::-1].transpose(1, 0, 2)
        )

    dx, dz, grit = turbulence(
        (f - (COUNT - FRAMES - OVERLAP)) / (FRAMES + OVERLAP), 716
    )
    x = (X + 0.5 - N / 2) * (span / N)
    y = (246 - Y - 0.5) * (span / N)
    u = (pivot[1] + x - origin[1]) / step - 0.5 + dx * 0.49
    if down:
        v = (origin[0] + step * smoke.shape[0] - pivot[0] + y) / step - 0.5 + dz * 0.48
    else:
        v = (pivot[2] + y - origin[2]) / step - 0.5 + dz * 0.63
    if col:
        raw = project(orient(smoke), None, step * 1.24)
        data = bilinear(raw, u, v)
        a = np.clip(data[..., 0] * (1 + 0.25 * grit), 0, 1) * smooth(0, 1.4, y) * MARGIN
        light = np.clip(data[..., 1:7] * (1 + 0.13 * grit[..., None]), 0, 1)
        rgb = (
            0.29
            + 0.62 * light[..., 2]
            + 0.29 * light[..., 1]
            + 0.11 * light[..., 5]
            + 0.056 * grit
        )[..., None] * np.array([0.53, 0.491, 0.455])
        layers = {"": rgb, "_rlt": light[..., :3], "_bbf": light[..., 3:]}
    else:
        flame = orient(grid(path, f, "flame", False))
        tau = optical_depth(orient(smoke) * step * 1.31, 1)
        heat = (flame**2.06 * np.exp(-tau)).sum(1).T
        # Suppress the duplicated border that clamping would otherwise create.
        inside = (u > 0) & (u < heat.shape[1] - 1) & (v > 0) & (v < heat.shape[0] - 1)
        hot = bilinear(heat, u, v) * np.clip(0.87 + grit * 0.49, 0.05, 1.67) * inside
        a = -np.expm1(-hot * 0.57) * smooth(0.02, 0.36, y) * MARGIN
        yellow = smooth(0.04, 4.37, hot)
        bright = smooth(3.25, 12.4, hot)
        layers = {
            "": np.stack(
                [
                    0.32 + 0.68 * smooth(0.015, 1.1, hot),
                    0.012 + 0.29 * yellow + 0.41 * bright,
                    0.001 + 0.013 * yellow + 0.22 * bright,
                ],
                axis=2,
            )
        }
    # Blend radiance in associated alpha, convert back once at the end.
    return {
        k: np.dstack((np.clip(rgb, 0, 1) * a[..., None], a)).astype("f")
        for k, rgb in layers.items()
    }


def tile(samples):
    data = sum(v * w for v, w in samples)
    data[..., :3] /= np.maximum(1e-7, data[..., 3:])
    quant = np.rint(255 * data.clip(0, 1)).astype("uint8")
    a = quant[..., 3]
    if a[MARGIN == 0].any() or a.max() < 120 or (a > 20).sum() < 100:
        raise ValueError("Clipped or blank tile")
    return quant


def wrap(alpha):
    delta = np.abs(alpha.astype("f") - np.roll(alpha, 1, axis=0)).mean((1, 2))
    if delta.min() <= 0 or delta[0] > np.median(delta[1:]) * 2.5:
        raise ValueError("Frozen or discontinuous loop")
    return round(float(delta[0] / np.median(delta[1:])), 4)


def export(root, dest):
    verify(root)
    dest.mkdir(exist_ok=False)
    records = []
    for name, (pivot, span, up) in LAYERS.items():
        sheets = {}
        alphas = []
        for i in range(FRAMES):
            stack = [(frame(root, name, f), w) for f, w in sources(i)]
            y, x = divmod(i, 8)
            for suffix in stack[0][0]:
                pixels = tile((sample[suffix], w) for sample, w in stack)
                if suffix not in sheets:
                    sheets[suffix] = np.empty((8 * N, 8 * N, 4), np.uint8)
                sheets[suffix][y * N : (y + 1) * N, x * N : (x + 1) * N] = pixels
                if not suffix:
                    alphas.append(pixels[..., 3])
                elif not np.array_equal(alphas[-1], pixels[..., 3]):
                    raise ValueError("Lighting coverage")
        ratio = wrap(np.stack(alphas))
        files = {}
        for suffix, pixels in sheets.items():
            fn = name + suffix + ".png"
            png(dest / fn, pixels)
            files[fn] = sha(dest / fn)
        rec = dict(
            name=name,
            duration_s=FRAMES / FPS,
            loop=True,
            frames=FRAMES,
            grid=[8, 8],
            tile_px=N,
            pivot_uv=[0.5, 246 / N],
            alpha="straight",
            order="row-major top left",
            colour="sRGB" if len(sheets) > 1 else "linear emissive",
            data_linear=list(files)[1:],
            texture=name + ".png",
            sha256=files,
            span_m=span,
            pivot_m=pivot,
            right=[0, 1, 0],
            up=up,
            plot="west_6",
            presentation_only=True,
            wrap_to_median_alpha_delta=ratio,
        )
        records.append(rec)
        print(name, ratio, flush=True)
        (dest / (name + ".json")).write_text(
            json.dumps(rec, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    (dest / "house_sheets.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    root, dest = sys.argv[sys.argv.index("--") + 1 :]
    export(Path(root).resolve(), Path(dest).resolve())
