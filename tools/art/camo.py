#!/usr/bin/env python3
"""Generate each faction's fictional camouflage as a seamless, tileable texture (#43, ADR-0010).

Patterns are generated, never copied from real ones (ADR-0008). Input: data/factions.json
(`art.pattern`, `art.palette`). Output: <out>/<faction>_camo.png (albedo, palette colours only) and
<out>/<faction>_camo_index.png (palette index * 64, for a mask-driven material in Unreal).

Tileable by construction: every noise field is white noise filtered in the frequency domain (FFT), which is
periodic, so the left edge continues the right edge and the top continues the bottom.
Deterministic: the same seed gives the same bytes.

    python tools/art/camo.py --out build/art/camo [--size 1024] [--seed 7]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATTERNS = ("organic", "dots", "digital", "angular", "woodland", "solid")


def field(rng: np.random.Generator, n: int, scale: float, aniso: float = 1.0) -> np.ndarray:
    """Periodic smooth noise in [0, 1]: Gaussian-filtered white noise. `scale` = blob size in pixels;
    aniso > 1 stretches blobs vertically (vegetation-like)."""
    white = rng.standard_normal((n, n))
    fx = np.fft.fftfreq(n)[None, :]
    fy = np.fft.fftfreq(n)[:, None] * aniso
    # Gaussian with spatial sigma = scale / 2.5 px, so visible blobs come out roughly `scale` px across.
    sigma = 2.5 / (2 * np.pi * max(scale, 1.0))
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * np.exp(-(fx * fx + fy * fy) / (2 * sigma * sigma))))
    out -= out.min()
    return out / max(out.max(), 1e-12)


def quantise(f: np.ndarray, cell: int) -> np.ndarray:
    """Pixelate a field into cell x cell blocks (digital patterns). n must be a multiple of cell."""
    n = f.shape[0]
    if n % cell:
        raise ValueError(f"tile size {n} is not a multiple of cell {cell}: the tile would not repeat seamlessly")
    blocks = f.reshape(n // cell, cell, n // cell, cell).mean(axis=(1, 3))
    return np.repeat(np.repeat(blocks, cell, axis=0), cell, axis=1)


def layers(fields: list[np.ndarray], cover: list[float]) -> np.ndarray:
    """Stack thresholded fields: index 0 is the base, each later field paints palette index i+1 where it
    is in its top `cover[i]` fraction. Later layers sit on top."""
    idx = np.zeros(fields[0].shape, dtype=np.uint8)
    for i, (f, c) in enumerate(zip(fields, cover), start=1):
        idx[f >= np.quantile(f, 1.0 - c)] = i
    return idx


def generate(pattern: str, k: int, n: int, seed: int) -> np.ndarray:
    """Palette-index image (values 0..k-1) of size n x n."""
    if pattern not in PATTERNS:
        raise ValueError(f"unknown camo pattern '{pattern}' (expected one of {PATTERNS})")
    if k < 2:
        raise ValueError(f"camo needs at least 2 palette colours, got {k}")
    if n < 256 or n & (n - 1):
        raise ValueError(f"tile size must be a power of two >= 256 (block grids must divide it), got {n}")
    rng = np.random.default_rng(seed)
    s = n / 1024.0  # pattern scale is defined at 1024 px per tile (~1.2 m of fabric)
    m = k - 1
    if pattern == "solid":
        # No camouflage (plain-coloured kit): the base colour only; fabric texture comes from the material.
        return np.zeros((n, n), dtype=np.uint8)
    if pattern == "organic":
        # Multi-terrain: soft, vertically stretched brush shapes at several sizes.
        fs = [field(rng, n, sc * s, aniso=1.5) for sc in (110, 80, 55, 30)][:m]
        return layers(fs, [0.45, 0.30, 0.18, 0.08][:m])
    if pattern == "woodland":
        # Bold, large, rounded shapes.
        fs = [field(rng, n, sc * s) for sc in (170, 120, 70)][:m]
        return layers(fs, [0.42, 0.26, 0.12][:m])
    if pattern == "dots":
        # Small distinct dots, clustered: a fine field picks dot sites, a coarse field gathers them into
        # clouds, and the darkest layer forms a few larger blotches underneath.
        cluster = field(rng, n, 140 * s)
        idx = np.zeros((n, n), dtype=np.uint8)
        blot = field(rng, n, 90 * s)
        idx[blot >= np.quantile(blot, 0.80)] = m
        covers = [0.16, 0.10, 0.07, 0.05]  # dot layers use every colour between base and blotch
        for i, cover in zip(range(1, m), covers):
            dots = field(rng, n, 9 * s) * (0.35 + cluster)
            idx[dots >= np.quantile(dots, 1.0 - cover)] = i
        return idx
    cell = max(4, int(round(8 * s)))
    cell = next(c for c in range(cell, 1, -1) if n % c == 0)
    if pattern == "digital":
        # Small square pixels, organic overall shapes.
        fs = [quantise(field(rng, n, sc * s), cell) for sc in (70, 45, 25)][:m]
        return layers(fs, [0.40, 0.25, 0.12][:m])
    # angular: big hard-edged blocks (4x and 8x pixels) with a sparse fine-pixel edge, so it reads
    # as a different family from "digital" even in similar colours
    fs = [quantise(field(rng, n, 160 * s), cell * 8), quantise(field(rng, n, 90 * s), cell * 4),
          quantise(field(rng, n, 30 * s), cell)][:m]
    return layers(fs, [0.45, 0.30, 0.10][:m])


def hex_rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def render(faction: dict, n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    palette = np.array([hex_rgb(c) for c in faction["art"]["palette"]], dtype=np.uint8)
    idx = generate(faction["art"]["pattern"], len(palette), n, seed)
    return palette[idx], idx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build" / "art" / "camo"))
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--factions", default=str(ROOT / "data" / "factions.json"))
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(json.loads(pathlib.Path(a.factions).read_text(encoding="utf-8"))["factions"]):
        rgb, idx = render(f, a.size, a.seed * 1000 + i)
        Image.fromarray(rgb, "RGB").save(out / f"{f['id']}_camo.png")
        Image.fromarray((idx * 64).astype(np.uint8), "L").save(out / f"{f['id']}_camo_index.png")
        print(f"{f['id']}: {f['art']['pattern']}, {len(f['art']['palette'])} colours")
    return 0


if __name__ == "__main__":
    sys.exit(main())
