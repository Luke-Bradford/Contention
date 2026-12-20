"""Reduce the private Wreck13 top and fitted rack. No engine or Blender dependencies."""

import json
from pathlib import Path
import sys

import numpy as np

from bough_field import Surface
import hay_field


def cloud(source):
    meshes = json.loads(source.read_bytes())
    socket, points = meshes["top"]
    return np.vstack((np.asarray(points) - socket, meshes["rack"][1]))


def supports(points):
    """Keep both faces of each occupied cell in the three planar projections."""
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Expected finite XYZ points")
    # Keep the continuous lower race and denser samples under the overhang.
    # A 52 cm projection alone lost up to 4 mm between adjacent supports.
    ids = set(np.flatnonzero((points[:, 2] < 11) | ((abs(points[:, 0]) > 130) & (points[:, 2] < 17))))
    under = {}
    for j in np.argsort(points[:, 2], kind="stable"):
        if points[j, 2] > 24:
            break
        under.setdefault(tuple(points[j, :2] // 18), j)
    ids.update(under.values())
    for i in range(3):
        a, b = np.delete(points, i, axis=1).T // 52
        order = np.lexsort((points[:, i], a, b))
        splits = np.flatnonzero((np.diff(a[order]) != 0) | (np.diff(b[order]) != 0)) + 1
        ids.update(order[np.r_[0, splits]])
        ids.update(order[np.r_[splits, len(points)] - 1])
    # Retain oblique extremes around the muzzle and basket corners as well.
    d = np.arange(512)
    z = (d + .5) / 256 - 1
    r = np.sqrt(1 - z * z)
    a = d * 2.399963229728653
    ids.update(np.argmax(np.einsum("ij,jk->ik", points, [r * np.cos(a), r * np.sin(a), z]), axis=0))
    if not 4 <= len(ids) <= 960:
        raise ValueError(f"Check turret contact budget ({len(ids)})")
    return points[sorted(ids)]


def write(source, dest):
    meshes = json.loads(source.read_bytes())
    pts = supports(cloud(source))
    # Mass proxy in the thick housing. Inverse inertia of a 250 x 390 x 106 cm box.
    centre = np.array([0., 0., 52.])
    size2 = np.square([250., 390., 106.])
    inverse = 12. / (size2.sum() - size2)
    surface = Surface(hay_field.surface()[0])
    dest.mkdir()
    with (dest / "ring.txt").open("x", encoding="ascii", newline="\n") as f:
        print(len(pts), file=f)
        np.savetxt(f, np.vstack((meshes["hull"][0], meshes["top"][0], centre, inverse, pts - centre)))
    with (dest / "earth.txt").open("x", encoding="ascii", newline="\n") as f:
        print(len(surface.xs), len(surface.ys), file=f)
        for row in (surface.xs, surface.ys, surface.edge):
            np.savetxt(f, 100. * np.asarray(row))
        np.savetxt(f, np.asarray(surface.points)[:, 2])


if __name__ == "__main__":
    write(*map(Path, sys.argv[1:]))
