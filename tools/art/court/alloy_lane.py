"""Bake a local lane cross-section from the same survey as Gun, in metres."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from alloy_grade import EAST, NORTH, SOUTH, WEST, RATE
from gun_lane import cut
from vale_edges import path
from vale_ground import noise, saturate


def section(line):
    p, normal = path(line, .57)
    first = np.flatnonzero(p[:, 0] < WEST - 8)[-1]
    p, normal = p[first:], normal[first:]
    if np.any(np.diff(p[:, 0]) <= 0) or p[-1, 0] < EAST + 4:
        raise ValueError("Expected the eastbound section of west_lane")
    x = np.arange(WEST * RATE, EAST * RATE + 1) / RATE
    y = np.arange(SOUTH * RATE, NORTH * RATE + 1)[:, None] / RATE
    cross = (y - np.interp(x, p[:, 0], p[:, 1])) * np.interp(x, p[:, 0], normal[:, 1])
    if np.min(np.abs(cross[[0, -1]])) < 5:
        raise ValueError("Lane leaves the detailed strip")
    wear = cut(x, y, line)
    shift = noise(x, y, 4.81, 938)
    crumbs = noise(x, y, .24, 466)
    seam = noise(x, y, .79, 447)
    wet = wear[..., 1] / 255.
    height = (wear[..., 0] - 128.) / 1600.
    # Raised, intermittently green crown, compacted wheel paths, scraped
    # shoulders and a shallow, broken drainage hollow along the north edge.
    d = np.abs(cross + .07 * seam + .05 * crumbs)
    middle = saturate((.52 - d + .09 * shift) * 4.) * saturate(.49 + .89 * shift + .21 * seam)
    apron = saturate((1.68 + .17 * shift + .12 * seam - d) * 3.)
    ridge = np.exp(-((d - 1.93 - .18 * shift) / .39) ** 2) * (.69 + .36 * seam)
    ditch = np.exp(-((cross - 2.67 - .34 * shift) / .46) ** 2) * saturate(.76 + .54 * shift)
    z = height * 1.32 + .041 * middle + .098 * ridge - .099 * ditch
    z += (.020 * seam + .015 * crumbs) * (1. - .74 * apron)
    fade = saturate(np.minimum(x - WEST, EAST - x) / 5.) * saturate(4.3 - d)
    z = np.clip(z, -.105, .105) * fade
    packed = np.stack((apron, middle, ridge + .44 * wet), axis=-1)
    result = np.empty(z.shape + (4,), dtype=np.uint8)
    result[:, :, 0] = np.rint(128 + z * 1000.)
    result[:, :, 1:] = np.rint(255. * saturate(packed) * fade[:, :, None])
    return result


def bake(dest):
    plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    lane, = (r for r in json.loads(plan)["terrain"] if r["class"] == "track" and r["id"] == "west_lane")
    raw = section(lane["line"]).tobytes()
    with dest.open("xb") as f:
        f.write(raw)
    print(sha256(raw).hexdigest(), len(raw))


if __name__ == "__main__":
    bake(Path(sys.argv[1]))
