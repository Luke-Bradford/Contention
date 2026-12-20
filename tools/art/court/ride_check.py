"""Compare the old and new positions of the imported FBX vertices against the Vale mesh."""

from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

from ride_bake import triangles, unpack
from tread_grade import fit, on_mesh, route_from
from till import GRADE


def verify(organic, playback, vertices):
    raw = (organic / ("grade-" + GRADE[:16] + ".rg32f")).read_bytes()
    if sha256(raw).hexdigest() != GRADE:
        raise ValueError("Unknown ground")
    g = np.frombuffer(raw, dtype="<f4").reshape(2049, 2049, 2)[:, :, 0]
    grid = g[1488:1649:4, 658:819:4].astype(float)

    def original(x, y):
        return on_mesh(lambda u, v: float(g[round(2 * v), round(2 * u)]), x, y)

    with np.load(vertices) as m:
        tx = m["x"].reshape(-1, 3)
        labels = m["k"].repeat(3)
        # Bound the error with the default half-precision UV channels.
        a = m["a"].ravel().astype("f2").astype(float)
        b = m["b"].ravel().astype("f2").astype(float)
    p = np.asarray(route_from((playback / "Track/poses.txt").read_text()))
    seats = json.loads((playback / "ride.json").read_bytes())["seats"]
    with Image.open(playback / "Ride.png") as im:
        bones = unpack(np.asarray(im))
    ticks = np.r_[np.nonzero((np.diff(p, axis=0) != 0).any(axis=1))[0], len(p) - 1]
    groups = {
        "shoes": (labels > 0) & (labels <= 172) & (((labels - 1) % 86) < 77),
        "body": (labels == 0) & (tx[:, 2] < 1.1),
        "wheels": (labels > 0) & (labels <= 172) & (((labels - 1) % 86) >= 77),
    }
    for part, mask in groups.items():
        q = np.unique(np.c_[tx[mask], labels[mask], a[mask], b[mask]], axis=0)
        for fitted in (False, True):
            x, y, h, k, dx, dz = q.T
            measures = []
            for t in ticks:
                east, north, yaw = p[t]
                if fitted:
                    z0, pitch, roll = seats[t]
                    if part != "body":
                        cx, cz, u, w = bones[t, k.astype(int) - 1].T
                        x = cx + u * dx - w * dz
                        h = cz + w * dx + u * dz
                else:
                    v = fit(original, east, north, yaw)
                    z0 = v.height + v.low + 0.0175
                    pitch, roll = np.radians(v.rotation(yaw)[1:])
                up = y * np.sin(roll) + h * np.cos(roll)
                fw = x * np.cos(pitch) - up * np.sin(pitch)
                lt = y * np.cos(roll) - h * np.sin(roll)
                world = z0 + x * np.sin(pitch) + up * np.cos(pitch)
                surface = triangles(
                    grid,
                    east + fw * np.cos(yaw) - lt * np.sin(yaw),
                    north + fw * np.sin(yaw) + lt * np.cos(yaw),
                )
                measures.append((world - surface).min())
            if not np.isfinite(measures).all() or (
                fitted and min(measures) < (-0.04 if part == "shoes" else 0)
            ):
                raise ValueError("Excess ground overlap " + part)
            print(
                playback.name,
                "fitted" if fitted else "stock",
                part,
                len(q),
                "minimum tick",
                ticks[np.argmin(measures)] + 100,
                "lowest and final clearance (cm)",
                np.round([min(measures) * 100, measures[-1] * 100], 2),
            )


if __name__ == "__main__":
    verify(*(Path(s) for s in sys.argv[1:]))
