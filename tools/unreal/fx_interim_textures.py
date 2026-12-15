"""Interim sprite atlases for the Niagara combat effects (#904), until the art flipbooks from the Blender gas sims arrive
(docs/art/claude-brief.md, "Combat presentation": 8 x 8 frames, 256 px per frame). Same layout, so the swap is one texture.

  python tools/unreal/fx_interim_textures.py --out Saved/Fx/904/tex

T_FxSmokeInterim.png  8 x 8 frames (row-major from the top left) of one billowing puff over its life: a noise-displaced
                      cluster of lobes in a small 3D density grid, ray-marched toward the viewer with light from above
                      (each voxel's light is the transmittance up to the top of the grid), so the puff shades its own
                      underside. RGB = baked light (grey), A = opacity. Over the 64 frames it swells, its lobes drift
                      up and its density thins from the edge in.
Deterministic (fixed seed), numpy only. Self-made, so no third-party texture enters the project (ADR-0009).
"""
import argparse
import os

import numpy as np
from PIL import Image

GRID = 72         # voxels per side of the density grid
FRAME_PX = 256    # atlas frame size
COLS = 8


def lattice_noise(shape, cells, rng, stretch=1.0):
    """Smooth value noise on a GRID^3 domain: random values on a lattice, trilinear with smoothstep. `stretch` > 1 makes the
    vertical axis (index 0) that many times coarser, so the noise runs in vertical streaks (the grain of thrown earth)."""
    counts = (max(1, int(round(cells / stretch))), cells, cells)
    lat = rng.random(tuple(c + 1 for c in counts)).astype(np.float32)
    axes = []
    for c in counts:
        t = np.linspace(0.0, c, shape[0], endpoint=False, dtype=np.float32)
        i = np.floor(t).astype(np.int32)
        f = t - i
        f = f * f * (3 - 2 * f)
        axes.append(((i, 1 - f), (np.minimum(i + 1, c), f)))
    out = np.zeros(shape, np.float32)
    for a, wa in axes[0]:
        for b, wb in axes[1]:
            for c, wc in axes[2]:
                out += lat[np.ix_(a, b, c)] * wa[:, None, None] * wb[None, :, None] * wc[None, None, :]
    return out


def fbm(rng, octaves=(3, 6, 12, 24), gains=(0.42, 0.28, 0.2, 0.1), stretch=2.5):
    n = sum(g * lattice_noise((GRID,) * 3, c, rng, stretch) for c, g in zip(octaves, gains))
    return (n - n.mean()) / n.std()                       # zero mean, unit spread: the displacement scale is set by the caller


def smoke_frames(seed=904):
    rng = np.random.default_rng(seed)
    noise_a = fbm(rng)
    noise_b = fbm(rng)
    ax = np.linspace(-1.0, 1.0, GRID, dtype=np.float32)
    # axes: z (up, index 0 = top), y (screen down... unused), x; the view looks along y
    Z, Y, X = np.meshgrid(-ax, ax, ax, indexing="ij")
    lobes = [(0.0, 0.0, -0.05, 0.62)] + [
        (rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.35), rng.uniform(0.3, 0.45)) for _ in range(9)
    ]
    frames = []
    for k in range(COLS * COLS):
        t = k / (COLS * COLS - 1)
        grow = 0.55 + 0.45 * (1 - (1 - t) ** 2)         # swells fast, then slowly
        rise = 0.18 * t
        field = np.full_like(X, -1.0)
        for (lx, ly, lz, r) in lobes:
            d = np.sqrt((X - lx * grow) ** 2 + (Y - ly * grow) ** 2 + (Z - (lz * grow + rise)) ** 2) / (r * grow)
            field = np.maximum(field, 1.0 - d)
        # noise displaces the surface; the second field fades in so the detail churns over the life
        n = np.sqrt(1 - t) * noise_a + np.sqrt(t) * noise_b
        dens = field + 0.4 * n    # strong, vertically grained displacement: feathered edges, not round billows (r6)
        thin = 0.22 * t ** 1.5                            # erodes from the edge in as it ages
        dens = np.clip((dens - thin) * 2.2, 0.0, 1.0) ** 1.6
        depth = 14.0 * (1 - 0.6 * t)                      # optical depth across the grid at full density: thinner late in life
        ext = dens * depth / GRID
        # light from straight above: transmittance from the top of the grid down to each voxel
        above = np.cumsum(ext, axis=0) - ext
        light = np.exp(-above * 0.9)
        lit = 0.22 + 0.78 * light                         # ambient floor so the underside is not black
        # march toward the viewer along y (front = index 0)
        alpha = 1.0 - np.exp(-ext)
        trans = np.cumprod(np.concatenate([np.ones_like(alpha[:, :1, :]), 1 - alpha[:, :-1, :]], axis=1), axis=1)
        col = np.sum(trans * alpha * lit, axis=1)
        a = 1.0 - np.prod(1 - alpha, axis=1)
        rgb = np.where(a > 1e-4, col / np.maximum(a, 1e-4), 0.0)
        frames.append((rgb, a))
    return frames


def to_atlas(frames):
    atlas = Image.new("RGBA", (FRAME_PX * COLS, FRAME_PX * COLS), (0, 0, 0, 0))
    for k, (rgb, a) in enumerate(frames):
        g = np.clip(rgb * 255, 0, 255).astype(np.uint8)
        al = np.clip(a * 255, 0, 255).astype(np.uint8)
        im = Image.fromarray(np.dstack([g, g, g, al]), "RGBA").resize((FRAME_PX, FRAME_PX), Image.BICUBIC)
        atlas.paste(im, ((k % COLS) * FRAME_PX, (k // COLS) * FRAME_PX))
    return atlas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "T_FxSmokeInterim.png")
    to_atlas(smoke_frames()).save(path)
    print(path)


if __name__ == "__main__":
    main()
