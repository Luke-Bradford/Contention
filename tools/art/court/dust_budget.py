"""Offline projection of four dust planes, including overlap and screen clipping."""

import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
import sys
import numpy as np

from grit_field import unpack_far
from grit_kit import check, tiles, HERE, PIN
from grit_layout import CUES, CUTS, DX, DZ, FAR_WIDTH, N, SPAN, WIDTH
from grit_view import SIZE, View, sample, sweep

BANDS = tuple(zip(CUTS[:-1], CUTS[1:], strict=True))
PITCH = SPAN / FAR_WIDTH
HALF = SPAN / 2
FULL = np.array([[-HALF, -HALF], [HALF, HALF]])
# Half-open texel boxes. A zero box means no density in this band.
EMPTY = [0, 0, 0, 0]
CENTRE = (493.0, 574.0, 11.8)


def support(tile):
    if tile.shape != (FAR_WIDTH, FAR_WIDTH, 4) or tile.dtype != np.uint8:
        raise ValueError("Wrong packed tile")
    if tile[[0, -1]].any() or tile[:, [0, -1]].any():
        raise ValueError("Need a clear filtering border")
    boxes = []
    for channel in tile.transpose(2, 0, 1):
        y, x = np.nonzero(channel)
        if not len(y):
            boxes.extend(EMPTY)
        else:
            boxes.extend(map(int, (x.min(), y.min(), x.max() + 1, y.max() + 1)))
    return boxes


def expand(box, direction, band):
    """Retain filtering and the furthest nonzero tap of grit_view.sweep."""
    if list(box) == EMPTY:
        return None
    x0, y0, x1, y1 = box
    if not (0 < x0 < x1 < FAR_WIDTH and 0 < y0 < y1 < FAR_WIDTH):
        raise ValueError("Bad band box")
    d = np.asarray(direction, dtype=float)
    if d.shape != (3,) or not np.isfinite(d).all() or d[2] <= 0:
        raise ValueError("Invalid view")
    low, high = BANDS[band]
    # One source texel for upsampling, a fine texel each for the shifted
    # lookup and final reconstruction. Use the entire original texel box.
    delta = PITCH + 2 * DX + 0.75 * (high - low) * DZ * np.abs(d[:2] / d[2])
    raw = np.array([[x0, y0], [x1, y1]]) * PITCH - HALF
    return np.clip(raw + np.stack((-delta, delta)), -HALF, HALF)


@dataclass
class Camera:
    eye: np.ndarray
    right: np.ndarray
    up: np.ndarray
    back: np.ndarray
    focal: float
    points: np.ndarray
    project = View.project


def camera_spec(view):
    return {
        name: getattr(view, name).tolist()
        for name in ("eye", "right", "up", "back", "points")
    } | {"focal": view.focal}


def replay(spec):
    return Camera(
        **{
            name: np.array(value) if name != "focal" else float(value)
            for name, value in spec.items()
        }
    )


def verify_projection(tile, boxes, direction):
    """Check all nonzero swept samples plus their final bilinear reach."""
    j, i = np.indices((WIDTH, WIDTH), dtype="f")
    for k, grid in enumerate(unpack_far(tile)):
        low, high = BANDS[k]
        rect = expand(boxes[k * 4 : k * 4 + 4], direction, k)
        fine = sample(grid, i * 0.5 - 0.25, j * 0.5 - 0.25)
        y, x = np.nonzero(sweep(fine, direction, high - low))
        if not len(x):
            if rect is not None:
                raise ValueError("Unexpected empty layer")
            continue
        if rect is None:
            raise ValueError("Missing layer")
        ends = np.array([[x.min(), y.min()], [x.max(), y.max()]])
        reach = np.clip((ends + np.array([[-0.5], [1.5]])) * DX - HALF, -HALF, HALF)
        if (rect[0] > reach[0]).any() or (rect[1] < reach[1]).any():
            raise ValueError("Clipped swept texels")


def clipped_area(polygon):
    """Clip a convex screen polygon to the viewport before measuring pixels."""
    for axis, edge, sign in ((0, 0, -1), (0, SIZE[0], 1), (1, 0, -1), (1, SIZE[1], 1)):
        if len(polygon) < 3:
            return 0.0
        result = []
        a = polygon[-1]
        da = (a[axis] - edge) * sign
        for b in polygon:
            db = (b[axis] - edge) * sign
            if da * db < 0:
                result.append(a + (b - a) * (da / (da - db)))
            if db <= 0:
                result.append(b)
            a, da = b, db
        polygon = result
    if len(polygon) < 3:
        return 0.0
    # Fan triangulation about the first vertex.
    v = np.asarray(polygon) - polygon[0]
    return abs(float(v[:-1, 0] @ v[1:, 1] - v[:-1, 1] @ v[1:, 0])) * 0.5


def area(view, origin, rect, band):
    (x, y), (u, v) = rect
    z = sum(BANDS[band]) * DZ * 0.5
    poly = [
        np.asarray(view.project(origin + [dx, dy, z])[:2])
        for dx, dy in [(x, y), (u, y), (u, v), (x, v)]
    ]
    return clipped_area(poly)


def burst():
    # Synthetic stress layout centred on the original street camera target.
    # No terrain, collision, event or gameplay meaning.
    return [
        (CUES[(i + j) % 2], np.array(CENTRE) + [(i - 2.5) * 6, (j - 2) * 6, 0])
        for j in range(5)
        for i in range(6)
    ]


def project(view, bounds, instances):
    # Every instance starts on frame zero. The reference also skips empty
    # bands. Clip to screen but ignore occlusion and count overlaps.
    full = np.zeros(N)
    trimmed = np.zeros(N)
    for cue, origin in instances:
        direction = view.eye - origin
        reference = [area(view, origin, FULL, k) for k in range(4)]
        for f, boxes in enumerate(bounds[cue]):
            for k in range(4):
                rect = expand(boxes[4 * k : 4 * k + 4], direction, k)
                if rect is None:
                    continue
                old = reference[k]
                new = area(view, origin, rect, k)
                if new > old + 1e-5:
                    raise ValueError("Larger than full plane")
                full[f] += old
                trimmed[f] += new
    if not (0 < trimmed.sum() < full.sum()) or full[[0, -1]].any():
        raise ValueError("No valid comparison")

    def stats(series):
        ratio = series / np.prod(SIZE)
        return dict(
            peak=round(float(ratio.max()), 4),
            peak_age=int(np.argmax(series)),
            mean=round(float(ratio.mean()), 4),
        )

    return dict(
        full=stats(full),
        trimmed=stats(trimmed),
        saving_percent=round(float(100 * (1 - trimmed.sum() / full.sum())), 2),
    )


def build(root):
    check(root)
    sheets = {cue: tiles(root / "Kit", cue, True) for cue in CUES}
    bounds = {cue: [support(tile) for tile in a] for cue, a in sheets.items()}
    pins = json.loads((HERE / PIN).read_bytes())["assets"]
    hashes = {p["cue"]: p["sha256"][p["cue"] + "_far.png"] for p in pins}
    evidence = {}
    cameras = {}
    for h in (40, 150):
        view = View(root, h)
        cameras[str(h)] = camera_spec(view)
        for cue, centre in [*zip(CUES, view.points, strict=True), *burst()]:
            for tile, row in zip(sheets[cue], bounds[cue], strict=True):
                verify_projection(tile, row, view.eye - centre)
        evidence[str(h)] = dict(
            road=project(view, bounds, [("road", view.points[0])]),
            verge=project(view, bounds, [("verge", view.points[1])]),
            thirty=project(view, bounds, burst()),
        )
    payload = bytes(v for cue in CUES for row in bounds[cue] for v in row)
    return dict(
        presentation_only=True,
        source_sha256=hashes,
        order=list(CUES),
        u8_sha256=hashlib.sha256(payload).hexdigest(),
        camera=cameras,
        area=evidence,
        boxes=bounds,
    )


def render(record):
    # One line per age so geometry changes are visible in the source diff.
    metadata = {k: v for k, v in record.items() if k != "boxes"}
    lines = [json.dumps(metadata, indent=2, allow_nan=False)[:-2] + ",", '  "boxes": {']
    for cue in CUES:
        lines.append(f'    "{cue}": [')
        lines.append(
            ",\n".join("      " + json.dumps(row) for row in record["boxes"][cue])
        )
        lines.append("    ]" + ("," if cue != CUES[-1] else ""))
    return "\n".join([*lines, "  }", "}"])


if __name__ == "__main__":
    (folder,) = sys.argv[1:]
    print(render(build(Path(folder))))
