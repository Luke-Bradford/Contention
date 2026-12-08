#!/usr/bin/env python3
"""Vehicle paint patterns for the slice factions (#360): large-scale tileable camouflage for M_Unit's camo slot on
vehicle surfaces whose vertex alpha is 1 (tools/unreal/vehicle_meshes.py). Generated, never copied (ADR-0008), with the
pattern code of tools/art/camo.py; colours from data/factions.json art.vehicle_paint (EDP: "four-tone khaki, olive and
brown"). ADC vehicles are flat tan (no camo surfaces), so only EDP gets a texture.

    python tools/unreal/vehicle_camo.py --out Saved/Units/camo [--size 1024] [--seed 11]
Writes <out>/<faction>_vehicle_camo.png. Same seed, same bytes.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "art"))
import camo  # noqa: E402  (tools/art/camo.py)

# Four-tone vehicle paint (sRGB), base colour first: khaki, olive, brown, near-black. Muted so the camo reads as paint
# under the overcast sky rather than as a uniform pattern.
VEHICLE_PAINT = {
    "edp": ("woodland", ["#6E6A4B", "#4A5135", "#5C4A34", "#2C2C25"]),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for i, (fid, (pattern, colours)) in enumerate(sorted(VEHICLE_PAINT.items())):
        palette = np.array([camo.hex_rgb(c) for c in colours], dtype=np.uint8)
        idx = camo.generate(pattern, len(palette), a.size, a.seed * 1000 + i)
        Image.fromarray(palette[idx], "RGB").save(out / f"{fid}_vehicle_camo.png")
        print(f"{fid}: {pattern}, {len(colours)} colours")
    return 0


if __name__ == "__main__":
    sys.exit(main())
