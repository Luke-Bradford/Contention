"""Count the pixels two stills differ in (#1174): the closed-hull switch test of tools/art/court/CLOSED_HULLS.md ("count pixels
with absolute linear luminance change over .004"), on the game's own 8-bit sRGB stills.

  python tools/unreal/shot_diff.py <folder> [--threshold 0.004] [--box x0 y0 x1 y1] [--prefix <capture name>]

Pairs every <name>_single.png in folder (the capture's numbered names: <Name>_<nn>_<view>.png) with its <view>_split.png and
prints the changed pixels per pair (full frame, or the box), and the noise pair (noise_<view>_single against <view>_single) first:
the floor any pair carries from the renderer's own frame-to-frame change. Codex counted one vehicle with shadows off; the game's
frames (temporal upscaling, Lumen) cross .004 almost everywhere, so #1174 counted each LTV's box at --threshold 0.05 and set it
against the noise pair in the same box.
"""
import argparse
import math
import os
import re
import sys

import numpy as np
from PIL import Image

THRESHOLD = 0.004  # CLOSED_HULLS.md


def linear_luminance(path):
    """Rec. 709 luminance of an 8-bit sRGB still, linear light 0..1."""
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def changed(a, b, threshold=THRESHOLD, box=None):
    """Pixels whose linear luminance differs by more than threshold (inside box = (x0, y0, x1, y1) if given). A box must lie
    inside the image with x0 < x1 and y0 < y1, and the threshold must be finite and in [0, 1): a slice past the edge would count
    a smaller region without a word."""
    if a.shape != b.shape:
        raise ValueError(f"sizes differ: {a.shape} and {b.shape}")
    if not (math.isfinite(threshold) and 0.0 <= threshold < 1.0):
        raise ValueError(f"threshold {threshold}: want a finite value in [0, 1)")
    d = np.abs(a - b)
    if box:
        x0, y0, x1, y1 = box
        height, width = d.shape
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise ValueError(f"box {tuple(box)} is not inside the {width} x {height} image")
        d = d[y0:y1, x0:x1]
    return int(np.count_nonzero(d > threshold))


def views(folder, prefix=None):
    """{view name: path} for the capture's stills (<Name>_<nn>_<view>.png). Name is prefix when given (it may hold underscores),
    else one run of letters and digits. Every other .png is listed on stderr, never dropped without a word."""
    pattern = (re.escape(prefix) if prefix else r"[A-Za-z0-9]+") + r"_\d+_(.+)\.png"
    out = {}
    for name in sorted(os.listdir(folder)):
        m = re.fullmatch(pattern, name)
        if m:
            out[m.group(1)] = os.path.join(folder, name)
        elif name.endswith(".png"):
            print(f"skipped {name}: not <Name>_<nn>_<view>.png (pass --prefix for a capture name with underscores)", file=sys.stderr)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--box", type=int, nargs=4)
    ap.add_argument("--prefix", help="the capture's -Name, when it holds underscores")
    args = ap.parse_args(argv)
    shots = views(args.folder, args.prefix)
    pairs = [(v, v[len("noise_"):]) for v in shots if v.startswith("noise_")]
    pairs += [(v, v[: -len("_single")] + "_split") for v in shots if v.endswith("_single") and not v.startswith("noise_")]
    for a, b in pairs:
        if b not in shots:
            print(f"{a}: no {b}")
            continue
        try:
            n = changed(linear_luminance(shots[a]), linear_luminance(shots[b]), args.threshold, args.box)
        except ValueError as e:
            raise SystemExit(f"{a}: {e}")
        print(f"{a[:-len('_single')] if a.endswith('_single') else a}: {n} pixels")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
