"""Following four pockets through the existing plume bake. Blender CPU only."""

from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_atlas import bilinear, smooth, project, png, X, Y, N, turbulence
from deck_atlas import load

# First solve frame and centre of each pocket in the original 10 cm grid.
TRACKS = ((47, 61, 39), (67, 72, 45), (89, 63, 44), (111, 70, 48))
STEPS = 16
TILE = 128
NAMES = ("drift_rlt.png", "drift_bbf.png")


def cell(folder, k, j):
    frame, cx, cz = TRACKS[k]
    d, _ = load(folder, "plume", frame + j)
    f = j / (STEPS - 1)
    # Follow a rising region in the 3D solve. The window expands with height.
    cx += 1.8 * f
    cz += 40 * f
    radius = 31 + 10 * f
    u, v, w = np.ogrid[: d.shape[0], : d.shape[1], : d.shape[2]]
    r = np.sqrt((u - cx) ** 2 + (v - 57) ** 2 + (w - cz) ** 2)
    d *= 1 - smooth(radius * 0.46, radius, r)
    field = project(d, None, 0.114)
    dx, dy, g = turbulence(f * 0.75, 1065 + k)
    x = (X + 0.5 - N * 0.5) * (radius * 2.34 / N)
    z = (N * 0.5 - Y - 0.5) * (radius * 2.34 / N)
    values = bilinear(field, x + cx + dx * 3.01, z + cz + dy * 2.93)
    # Fit the guard before downsampling. Both sheets get exactly the same
    # coverage, including the moving edges.
    rim = smooth(16, 29, np.minimum.reduce((X, Y, N - 1 - X, N - 1 - Y)))
    alpha = np.clip(values[..., 0] * (1.1 + 0.39 * g) - 0.102, 0, 1) * rim
    alpha = 1 - (1 - alpha) ** 2.65
    light = np.clip(values[..., 1:7] * (1 + 0.13 * g[..., None]), 0, 1)
    # Reduce linear light already multiplied by coverage. At runtime a
    # sample with zero alpha contributes nothing, even along the tile edge.
    data = np.concatenate((light * alpha[..., None], alpha[..., None]), axis=-1)
    data = data.reshape(TILE, 2, TILE, 2, 7).mean(axis=(1, 3))
    return np.rint(255 * data).astype(np.uint8)


def pack(sequence):
    if sequence.shape != (64, TILE, TILE, 7) or sequence.dtype != np.uint8:
        raise ValueError("Expected 64 six-way smoke cells")
    atlas = (
        sequence.reshape(8, 8, TILE, TILE, 7)
        .transpose(0, 2, 1, 3, 4)
        .reshape(8 * TILE, 8 * TILE, 7)
    )
    return atlas[:, :, [0, 1, 2, 6]], atlas[:, :, [3, 4, 5, 6]]


def bake(root):
    folder = root.parent / "WreckFire"
    dest = root / "Kit"
    if dest.exists():
        raise FileExistsError(dest)
    frames = []
    for k in range(len(TRACKS)):
        frames.extend(cell(folder, k, j) for j in range(STEPS))
        print("Sequence", k, flush=True)
    images = pack(np.stack(frames))
    dest.mkdir()
    for name, image in zip(NAMES, images, strict=True):
        png(dest / name, image)


if __name__ == "__main__":
    (folder,) = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(folder).resolve(strict=True))
