"""Fit one convex outline around the four #981 trail cells. Leave their UVs in place."""

import json
from math import sin, cos
from pathlib import Path
import sys
import numpy as np

from deck_check import sheet
from deck_draw import COUNT, SECONDS, Court, knots, smoke_origin
from deck_fire import HEIGHT, WIDTH, HERE, checked

N = 256
SQUARE = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
MIPS = (1, 2, 4)
# Four axial and eight oblique supports, shared by every particle in the draw.
NORMALS = [(a, b) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]
NORMALS += [
    (x * a, y * b) for a, b in ((1, 2), (2, 1)) for x in (-1, 1) for y in (-1, 1)
]


def clip(poly, normal, edge):
    """Sutherland-Hodgman against one upper bound."""
    if not len(poly):
        return poly
    out = []
    p = poly[-1]
    dp = p @ normal - edge
    for q in poly:
        dq = q @ normal - edge
        if dp * dq < 0:
            out.append(p + (q - p) * (dp / (dp - dq)))
        if dq <= 0:
            out.append(q)
        p, dp = q, dq
    return np.asarray(out, dtype=float).reshape(-1, 2)


def area(poly):
    if len(poly) < 3:
        return 0.0
    x, y = poly.T
    return float((x @ np.roll(y, -1) - y @ np.roll(x, -1)) * 0.5)


def support(alpha, step):
    # One nonzero sample can influence the full filter square from the
    # preceding sample centre to the following one in each direction.
    if (
        step not in MIPS
        or alpha.shape not in ((4, N, N), (64, 128, 128), (2, 128, 128))
        or alpha.dtype != np.uint8
    ):
        raise ValueError("Bad trail or mip")
    count, n, _ = alpha.shape
    mask = alpha.reshape(count, n // step, step, n // step, step).max(axis=(2, 4))
    if not mask.any(axis=(1, 2)).all():
        raise ValueError("Empty cell")
    y, x = np.nonzero(mask.any(axis=0))
    centres = (np.column_stack((x, y)) + 0.5) * step
    corners = (centres[:, None, :] + step * (2 * SQUARE - 1)).reshape(-1, 2)
    if corners.min() < 1 or corners.max() > n - 1:
        raise ValueError("Insufficient guard")
    return corners


def contains(poly, points):
    for p, q in zip(poly, np.roll(poly, -1, axis=0), strict=True):
        edge = q - p
        if (
            np.min(edge[0] * (points[:, 1] - p[1]) - edge[1] * (points[:, 0] - p[0]))
            < -1e-7
        ):
            return False
    return True


def outline(alpha, *, steps=MIPS):
    if steps not in (MIPS, (1,)):
        raise ValueError("Unknown filter footprint")
    corners = np.concatenate([support(alpha, step) for step in steps])
    npx = alpha.shape[-1]
    poly = SQUARE * npx
    for n in NORMALS:
        # Include a further source pixel along both axes for rounding.
        poly = clip(poly, n, np.max(corners @ n) + abs(n[0]) + abs(n[1]))
    poly = np.round(poly / npx, 8)
    # Parallel supports can produce the same corner after rounding.
    poly = poly[np.any(poly != np.roll(poly, 1, axis=0), axis=1)]
    if (
        not 3 <= len(poly) <= len(NORMALS)
        or not 0 < area(poly) < 1
        or not contains(poly, corners / npx)
    ):
        raise ValueError("Support escaped the outline")
    triangles = [[0, i, i + 1] for i in range(1, len(poly) - 1)]
    if any(area(poly[tri]) <= 0 for tri in triangles):
        raise ValueError("Degenerate fan")
    return poly, triangles


def clipped_area(pixels):
    for normal, edge in (((-1, 0), 0), ((0, -1), 0), ((1, 0), WIDTH), ((0, 1), HEIGHT)):
        pixels = clip(pixels, normal, edge)
    return max(0.0, area(pixels))


def project(poly, x, y, side, angle):
    c, s = cos(angle), sin(angle)
    return clipped_area((poly - 0.5) @ np.array([[c, s], [-s, c]]) * side + [x, y])


def measure(court, poly):
    origin = smoke_origin(court.sources.mean(axis=0), court.smoke, True)
    rows = []
    for i in range(COUNT):
        row = np.zeros(2)
        for point, _, size, _, angle in knots(
            origin, court.right, i * SECONDS / COUNT, True
        ):
            x, y, _, scale = court.project(point)
            row += [project(p, x, y, scale * size, angle) for p in (SQUARE, poly)]
        rows.append(row)
    values = 100 * np.asarray(rows) / (WIDTH * HEIGHT)
    if np.any(values[:, 1] > values[:, 0] + 1e-6):
        raise ValueError("Impossible coverage")
    return {
        key: dict(
            mean=round(float(v.mean()), 3), p95=round(float(np.percentile(v, 95)), 3)
        )
        for key, v in zip(("quad", "outline"), values.T, strict=True)
    }


def record(root):
    file = "wreck_curls.png"
    source = json.loads((HERE / "wreck_fire.json").read_bytes())["sha256"][file]
    atlas = root / "Kit/Textures" / file
    checked(atlas, source)
    alpha = sheet(atlas, 2)[..., 3]
    poly, tri = outline(alpha)
    return dict(
        texture=file,
        sha256=source,
        grid=[2, 2],
        tile_px=N,
        pivot_uv=[0.5, 0.5],
        uv_origin="top left per cell",
        uv=poly.tolist(),
        triangles=tri,
        box_filter_steps=list(MIPS),
        area_fraction=round(area(poly), 6),
        trail_only_screen_percent={
            str(h): measure(Court(root, f"day{h}"), poly) for h in (40, 150)
        },
    )


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    if mode not in ("candidate", "verify"):
        raise ValueError(mode)
    data = record(Path(folder).resolve(strict=True))
    if mode == "verify" and data != json.loads(
        (HERE / "smoke_bounds.json").read_bytes()
    ):
        raise ValueError("Unexpected mesh or coverage")
    print(json.dumps(data, indent=2))
