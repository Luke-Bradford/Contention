"""West lane study only. Cut worn channels through the existing track, in metres."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from vale_edges import path
from vale_ground import noise, saturate
from vale_map_digest import map_digests

X, Y, SPAN, RATE = 304, 720, 128, 16
SIZE = SPAN * RATE


def cut(x, y, line):
    """Resample the same curved west lane and tyre centres as the Vale wear mask."""
    p, normal = path(line, 0.57)
    start = np.flatnonzero(p[:, 0] < X - 8)[-1]
    p, normal = p[start:], normal[start:]
    if np.any(np.diff(p[:, 0]) <= 0) or p[-1, 0] < X + SPAN + 4:
        raise ValueError("Expected the eastbound section of west_lane")
    centre = np.interp(x, p[:, 0], p[:, 1])
    adjacent = np.interp(x, p[:, 0], normal[:, 1])
    cross = (y - centre) * adjacent
    patch = noise(x, y, 1.67, 916)
    gravel = noise(x, y, 0.114, 612)
    clod = noise(x, y, 0.34, 582)
    fade = saturate(np.minimum(x - X - 1, X + SPAN - 1 - x) / 6)
    d = abs(cross + 0.09 * clod + 0.10 * gravel)
    apron = saturate((1.92 + 0.17 * patch - d) * 3.9) * fade
    wear = np.zeros_like(cross)
    lip = wear.copy()
    for side in (-1, 1):
        offset = side * (0.82 + 0.093 * np.sin(p[:, 0] * 0.49 + p[:, 1] * 0.33))
        stripe = p + normal * offset[:, None]
        if np.any(np.diff(stripe[:, 0]) <= 0):
            raise ValueError("Folded tyre path")
        delta = (y - np.interp(x, stripe[:, 0], stripe[:, 1])) * adjacent
        radius = abs(delta + 0.039 * clod + 0.046 * gravel)
        width = 0.212 + 0.051 * patch + 0.046 * clod
        wear = np.maximum(wear, saturate((width - radius) * 9))
        lip = np.maximum(lip, saturate(1 - abs(radius - width - 0.052) * 10))
    drainage = noise(x, y, 3.25, 58)
    wet = saturate(0.43 + 0.71 * patch - 0.38 * gravel + 0.23 * clod - 0.36 * drainage)
    rut = wear * (0.47 + 0.53 * wet)
    tuft = saturate(1.21 - d * 1.8 + 0.65 * clod - 0.53 * gravel) * saturate(patch + 0.33)
    relief = 0.022 * lip - 0.052 * rut + 0.017 * gravel + 0.014 * clod + 0.024 * tuft
    # R is centred relief. G is wet tyre pressure. B varies from clay to raised spoil and grass.
    return np.stack((128 + 1600 * apron * relief, 255 * rut * wet * apron,
                     (90 + 35 * lip + 52 * gravel + 26 * clod + 145 * tuft) * apron), axis=-1)


def verge(line):
    """Prefer banks of tall growth separated by open lengths of shoulder."""
    p, normal = path(line, 0.57)
    rng = np.random.default_rng(223)
    rows = []
    for (x, y), (nx, ny) in zip(p, normal):
        if not X + 2 < x < X + SPAN - 2 or y < 746:
            continue
        for side in (-1, 1):
            patch = noise(np.array([x]), np.array([y + side * 3]), 3.1, 625)[0]
            count = round(max(0, 3 + 5 * float(patch)) * min(1., (x - X) / 9., (X + SPAN - x) / 9.))
            for _ in range(count):
                d = side * rng.uniform(1.85, 3.43)
                east, north = x + nx * d + rng.uniform(-.28, .28), y + ny * d
                rows.append([int(rng.integers(4)), east, north, rng.uniform(0, 6.28),
                             rng.uniform(.41, .84), rng.uniform(.17, .44) * (abs(d) - 1.11)])
    return rows


def bake(folder):
    raw = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    track, = (r for r in json.loads(raw)["terrain"] if r["id"] == "west_lane" and r["class"] == "track")
    image = np.zeros((SIZE, SIZE, 3), np.uint8)
    image[:, :, 0] = 128
    i = np.arange(SIZE)
    for j in range(0, SIZE, 64):
        x = X + (i + 0.5) / RATE
        y = Y + (j + np.arange(64)[:, None] + 0.5) / RATE
        if y.max() < 745 or y.min() > 814:
            continue
        image[j:j+64] = np.clip(np.rint(cut(x, y, track["line"])), 0, 255).astype(np.uint8)
    plants = verge(track['line'])
    folder.mkdir()
    dest = folder / "Ruts.png"
    Image.fromarray(image).save(dest)
    pin = dict(map_sha256=map_digests(raw)[0], sha256=sha256(dest.read_bytes()).hexdigest(), plants=plants)
    (folder / "ruts.json").write_text(json.dumps(pin, indent=2) + "\n", encoding="utf8")
    print(pin["sha256"], len(plants))


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
