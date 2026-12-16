"""Fit one fixed contour around all 64 frames. Tile UVs start at top left."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from house_clock import HERE
from house_verify import release, pinned


def bounds(alpha, padding=3.0):
    rows, cols = np.nonzero(alpha)
    if not len(cols) or alpha.shape != (256, 256):
        raise ValueError("Missing coverage")
    xy = np.stack([cols + 0.5, rows + 0.5], axis=-1)
    # Intersect 12 supporting lines of the union, with a filtering margin.
    a = np.arange(12) * np.pi / 6
    normals = np.stack([np.cos(a), np.sin(a)], 1)
    offsets = (xy @ normals.T).max(0) + padding
    polygon = []
    for i in range(12):
        p = np.linalg.solve(normals[[i - 1, i]], offsets[[i - 1, i]]).round(3)
        if np.any(p < 0) or np.any(p > 256):
            raise ValueError("Filtering margin crosses tile")
        polygon.append(p)
    p = np.array(polygon)
    for x, y in zip(p, np.roll(p, -1, axis=0), strict=True):
        edge = y - x
        if np.linalg.norm(edge) < 0.001:
            raise ValueError("Coincident corners")
        inside = (xy - x) @ np.array([-edge[1], edge[0]]) / np.linalg.norm(edge)
        if inside.min() < padding - 0.01:
            raise ValueError("Coverage outside trim")
    return p.tolist()


def sheets_hash():
    raw = json.loads((HERE / "house_sheets.json").read_bytes())
    return sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()


def fit(root):
    from PIL import Image

    release(root)
    profile = {}
    for s in json.loads((HERE / "house_sheets.json").read_bytes()):
        with Image.open(root / "Sheets" / s["texture"]) as img:
            a = np.asarray(img.getchannel("A")).reshape(8, 256, 8, 256)
            profile[s["name"]] = bounds(a.max((0, 2)))
    return dict(source=sheets_hash(), corners_px=profile)


def check_cards(root):
    data = fit(root)
    if data != pinned(root / "Sheets", "house_cards.json"):
        raise ValueError("Stale card contours")


def write_cards(root):
    record = fit(root)
    path = root / "Sheets/house_cards.json"
    if path.exists():
        if json.loads(path.read_bytes()) == record:
            return
        raise ValueError(
            "Different trim already present. Rebuild into a fresh Sheets directory."
        )
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3 and sys.argv[2] == "--write":
        write_cards(root)
    else:
        check_cards(root)
