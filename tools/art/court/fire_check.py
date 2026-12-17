"""Compare full and bounded ray paths at every phase, both cameras."""

import json
from pathlib import Path
import sys
import numpy as np

from fire_study import Volume
from fire_volume import LENGTH


def profile(root, h):
    c = Volume(root, h)
    layers = {"high": c.high, "low": c.low, "road": c.run, "reflection": c.mirror}
    counts = {name: [] for name in layers}
    for i in range(LENGTH):
        for name, ray in layers.items():
            phase = (i + 29) % LENGTH if name == "low" else i
            field = ray.field(c.data[ray.kind][phase], 1.0, 3.18)
            ref = ray.integrate(field)
            full = ray.samples
            result = ray.integrate(field, c.limits[ray.kind][phase])
            if not np.array_equal(result, ref):
                raise ValueError(f"Image drift {h} {name} {i}")
            counts[name].append((full, ray.samples))
    result = {}
    for name, rows in [
        *counts.items(),
        ("total", np.sum(list(counts.values()), axis=0)),
    ]:
        full, limits = np.asarray(rows).T
        if not np.all(full == full[0]):
            raise ValueError(f"Variable full sample count {h} {name}")
        result[name] = dict(
            full=int(full[0]),
            mean=round(float(limits.mean()), 2),
            peak=int(limits.max()),
        )
    return result


if __name__ == "__main__":
    folder, height = sys.argv[1:]
    print(json.dumps(profile(Path(folder).resolve(strict=True), int(height)), indent=2))
