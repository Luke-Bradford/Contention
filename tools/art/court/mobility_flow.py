"""Carry only new wisps with the moving body. Old smoke stays on the street."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mobility import CONTACT, LAST, TAKES, through, verify


def records(air, take, contacts):
    for item in air.emitters()["target"]:
        time, p, v, size, life, gain, kind, flat = item
        # Lift the hot curl clear of the falling metal. The denser grit at
        # the verge comes from the separate landings below.
        if time >= CONTACT and kind in (0, 1):
            v = v + np.array((0.37, 0.38, 1.07))
            size *= 0.73
            gain *= 0.63
        if time >= CONTACT and kind == 2:
            gain *= 0.48
            flat *= 0.74
        if take == "roll" and kind == 3:
            p = p.copy()
            p[0] += through(time) - air.travel(time)
        yield time, p, v, size, life, gain, kind, flat
    if take == "hold":
        rng = np.random.default_rng(910)
        u = rng.uniform
        for time, centre in zip(contacts, (3.66, -0.74), strict=True):
            for _ in range(12):
                yield (
                    time + u(0, 3),
                    np.array((centre + u(-1.27, 1.24), -3.23 + u(-0.26, 0.24), 0.21)),
                    np.array([u(-0.41, 0.73), u(-0.68, 0.43), u(0.04, 0.32)]),
                    u(0.3, 0.72),
                    u(0.54, 1.03),
                    u(0.38, 0.97),
                    2,
                    0.41,
                )


def bake(folder, support, take):
    import openvdb as vdb

    sys.path.insert(0, str(support))
    import armour_flow as air

    spec = verify(folder / "Kit")
    if take not in TAKES:
        raise ValueError("Outcome")
    dest = folder / ("wake_" + take)
    dest.mkdir(exist_ok=False)
    if take == "roll":
        corner, (_, y, z) = air.BINS["target"]
        air.BINS["target"] = corner, (564, y, z)
    events = list(records(air, take, spec["contact_frames"]))
    field = air.fields()
    for f in range(CONTACT, LAST + 1):
        grids = air.bake(field, "target", f, events)
        vdb.write(str(dest / f"target_{f:04}.vdb"), grids)
        if f % 24 == 0:
            print(f, grids[0].activeVoxelCount(), flush=True)


if __name__ == "__main__":
    root, support, take = sys.argv[sys.argv.index("--") + 1 :]
    bake(Path(root).resolve(), Path(support).resolve(), take)
