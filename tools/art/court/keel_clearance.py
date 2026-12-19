"""Clearance in millimetres against both triangles of every nonuniform field cell."""

import json
from pathlib import Path
import sys

import numpy as np

from bough_field import Surface
import hay_field
from keel_table import cloud
from keel_take import Landing


def gaps(surface, points, rows):
    xs, ys, edge = (np.asarray(a) * 100 for a in (surface.xs, surface.ys, surface.edge))
    h = np.asarray(surface.points)[:, 2].reshape(len(ys), len(xs))
    for start in range(0, len(rows), 16):
        batch = np.asarray(rows[start:start + 16])
        xyz = batch[:, None, 1:4] + points @ batch[:, 4:13].reshape(-1, 3, 3)
        x, y, z = xyz.transpose(2, 0, 1)
        i = xs.searchsorted(x, side="right") - 1
        if i.min() < 0 or i.max() >= len(xs) - 1:
            raise ValueError("Outside strip length")
        u = (x - xs[i]) / (xs[i+1] - xs[i])
        q = y - ((1-u)*edge[i] + u*edge[i+1])
        j = ys.searchsorted(q, side="right") - 1
        if j.min() < 0 or j.max() >= len(ys) - 1:
            raise ValueError("Outside strip width")
        v = (q - ys[j]) / (ys[j+1] - ys[j])
        a, b, c, d = h[j, i], h[j, i+1], h[j+1, i], h[j+1, i+1]
        ground = np.where(u+v <= 1, a + u*(b-a) + v*(c-a), d + (1-u)*(c-d) + (1-v)*(b-d))
        yield from 10 * (z - ground).min(axis=1)


def verify(file, trace):
    landing = Landing(trace)
    surface = Surface(hay_field.surface()[0])
    points = cloud(file) + json.loads(file.read_bytes())["top"][0]
    result = np.fromiter(gaps(surface, points, landing.rows), float)
    print(len(points), "vertices", len(result), "ticks", result.min(), "mm min", result[-1], "mm final")
    if result.min() < -1. or abs(result[-1]) > 1.:
        raise ValueError("Check contact supports")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
