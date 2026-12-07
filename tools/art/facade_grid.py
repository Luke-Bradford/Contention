"""Find the panel joints of a straight-on (orthographic) facade image, to check it against its spec (#52).

A painted facade (generated over a layout from tools/art/facade_spec.py) is the colour source for a building
whose geometry comes from the same spec. Before it is used, the painted joints must sit where the spec says.
Panel joints are thin dark lines that run along the whole facade; this finds them in pixels.

Pure numpy + Pillow, so it runs and is tested outside Blender:
    python tools/art/facade_grid.py facade.png
"""
from __future__ import annotations

import argparse
import pathlib

import numpy as np


def luminance(path: pathlib.Path) -> np.ndarray:
    """Image as float luminance in 0..1, shape (h, w), top row first."""
    from PIL import Image  # imported here so Blender (no Pillow) can use the rest of this module

    img = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    return img @ np.array([0.2126, 0.7152, 0.0722])


def continuity(lum: np.ndarray, k: int = 8, delta: float = 0.03) -> np.ndarray:
    """For each column, the share of rows where that pixel is darker than BOTH pixels k to its left and right
    by `delta`. A panel joint is a thin dark line along the whole facade, so it scores near 1; a window edge
    only along the window's height."""
    left = np.pad(lum, ((0, 0), (k, 0)), mode="edge")[:, :-k]
    right = np.pad(lum, ((0, 0), (0, k)), mode="edge")[:, k:]
    dark = (left - lum > delta) & (right - lum > delta)
    return dark.mean(axis=0)


def peaks(score: np.ndarray, min_gap: int, level: float) -> list[int]:
    """Positions where `score` >= level; hits closer than `min_gap` merge (strongest wins). A joint line
    several pixels wide scores about equally across its width: the hit is the centre of that line (the run of
    pixels within 80% of the peak), not its first pixel, and the whole run counts as one hit however wide it
    is. The tolerance keeps a small dip inside a noisy line from splitting it."""
    out: list[int] = []
    taken = np.zeros(len(score), dtype=bool)  # pixels already part of an accepted (or merged) line
    for i in sorted(np.flatnonzero(score >= level).tolist(), key=lambda i: -score[i]):
        if taken[i]:
            continue
        lo = hi = i
        while lo > 0 and score[lo - 1] >= 0.8 * score[i]:
            lo -= 1
        while hi < len(score) - 1 and score[hi + 1] >= 0.8 * score[i]:
            hi += 1
        taken[lo:hi + 1] = True
        c = (lo + hi) // 2
        if all(abs(c - j) >= min_gap for j in out):
            out.append(c)
    return sorted(out)

def vertical_joints(lum: np.ndarray, min_gap: int, level: float = 0.5) -> list[int]:
    return peaks(continuity(lum), min_gap, level)


def horizontal_joints(lum: np.ndarray, xs: list[int], min_gap: int, level: float = 0.45) -> list[int]:
    """Window heads, sills and balcony rails line up across a facade, so a whole-width score is fooled by
    them. A real joint crosses every bay: score each bay (between vertical joints `xs`) separately; with 3+
    bays the second-weakest decides (a balcony's glazing can hide the joint in one bay)."""
    edges = [0, *xs, lum.shape[1]]
    per_bay = [continuity(lum[:, a + 4:b - 4].T) for a, b in zip(edges, edges[1:]) if b - a > 16]
    if not per_bay:
        return peaks(continuity(lum.T), min_gap, level)
    stack = np.sort(np.array(per_bay), axis=0)
    score = stack[1] if len(stack) >= 3 else stack[0]
    score = np.maximum.reduce([np.roll(score, s) for s in (-2, -1, 0, 1, 2)])  # painted joints wobble a little
    return peaks(score, min_gap, level)


def check(lum: np.ndarray, want_xs: list[float], want_ys: list[float], tol: float) -> dict:
    """Compare painted joints with the spec's joint positions (px). Every wanted joint must have a painted one
    within `tol` px. Returns the found joints and the worst error per axis (inf if one is missing)."""
    h, w = lum.shape
    gap_x = int(min(np.diff([0, *want_xs, w]))) // 2 if want_xs else w // 4
    gap_y = int(min(np.diff([0, *want_ys, h]))) // 2 if want_ys else h // 4
    xs = vertical_joints(lum, max(gap_x, 8))
    ys = horizontal_joints(lum, xs, max(gap_y, 8))

    def worst(found: list[int], want: list[float]) -> float:
        return max((min((abs(f - v) for f in found), default=float("inf")) for v in want), default=0.0)

    ex, ey = worst(xs, want_xs), worst(ys, want_ys)
    return {"xs": xs, "ys": ys, "err_x": ex, "err_y": ey, "ok": ex <= tol and ey <= tol}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    a = ap.parse_args()
    lum = luminance(pathlib.Path(a.image))
    xs = vertical_joints(lum, lum.shape[1] // 12)
    ys = horizontal_joints(lum, xs, lum.shape[0] // 27)
    print(f"vertical joints {xs}\nhorizontal joints {ys}")


if __name__ == "__main__":
    main()
