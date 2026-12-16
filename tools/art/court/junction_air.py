"""Private animated source volume shared by the two heights and both skies."""

from pathlib import Path
from random import Random
import sys
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junction_clock import HERE

PIVOT = (510.1, 581.0, 11.78)
SIDE = "junction"
CORNER = (-8.36, -6.16, -0.11)
SHAPE = (280, 244, 154)
FIRST, LAST = 24, 206
COOL = 228
ENERGY = (0.29, 0.22, 0.35, 0.72, 0.43, 0.81, 1.14, 1.07, 0.31, 0.59, 1.02)


def local(p):
    x, y, z = np.array(p) - PIVOT
    return np.array([y, -x, z])


def plumes():
    r = Random(932).uniform
    events = json.loads((HERE / "junction_take.json").read_bytes())["events"]
    for event, mass in zip(events, ENERGY, strict=True):
        a = local(event["from_m"])
        d = local(event["to_m"]) - a
        d = d / np.linalg.norm(d)
        start = event["departure"]
        for i in range(6):
            v = d * r(0.31, 2.67) + [r(-0.56, 0.58), r(-0.7, 0.81), r(-0.09, 0.94)]
            yield (
                start + r(0, 0.8),
                a,
                v,
                r(0.46, 1.05) * (0.52 + mass),
                r(1.08, 1.61),
                r(0.32, 0.49) + 0.19 * mass,
                1,
                r(0.58, 1.12),
            )
        # The wider, low cloud dissipates first. Keep space between contacts.
        if mass >= 0.57:
            for i in range(9):
                p = a + np.array([r(-0.68, 0.63), r(-0.55, 0.36), 0])
                p[2] = r(0.09, 0.26)
                v = np.array([r(-2.8, 2.7), r(-1.55, 1.82), r(0.06, 0.28)])
                yield (
                    start + r(0.6, 2.28),
                    p,
                    v,
                    r(0.7, 1.7) * mass,
                    r(0.84, 1.26),
                    r(0.44, 0.74),
                    2,
                    0.29,
                )


def bake(dest, support):
    import openvdb as vdb

    sys.path.insert(0, str(support))
    import armour_flow as air

    dest.mkdir(exist_ok=False)
    air.BINS[SIDE] = (CORNER, SHAPE)
    field = air.fields()
    events = list(plumes())
    for f in range(FIRST, LAST + 1):
        grids = air.bake(field, SIDE, f, events)
        vdb.write(str(dest / f"wake_{f:04}.vdb"), grids)
        if f % 12 == 0:
            print(f, grids[0].activeVoxelCount(), flush=True)

    tail = air.emitters()["target"]
    for f in range(FIRST, COOL + 1):
        grids = air.bake(field, "target", f, tail)
        vdb.write(str(dest / f"target_{f:04}.vdb"), grids)
        if f % 24 == 0:
            print(f, grids[0].activeVoxelCount(), flush=True)


if __name__ == "__main__":
    folder, vehicle = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(folder).resolve(), Path(vehicle).resolve())
