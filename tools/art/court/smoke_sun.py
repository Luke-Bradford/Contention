"""Estimate the sunlight available on each receiver in the fixed street shot."""

import json
from pathlib import Path
import sys
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_fire import HEIGHT, WIDTH, HEIGHTS
from deck_scene import passes
from runoff_scene import basis


def render(court, h):
    if h not in HEIGHTS:
        raise ValueError("Camera height")
    folder = court / "Organic/Runoff" / f"day{h}"
    dest = court / "Organic/Drift" / f"day{h}"
    if dest.exists():
        raise FileExistsError(dest)
    reference = json.loads((folder / "scene.json").read_bytes())
    sc, rec, lamps = basis(court, h, reference["samples"])
    if json.loads(json.dumps(rec)) != reference:
        raise ValueError("Different camera or scene")
    for lamp, _ in lamps:
        lamp.energy = 0
    sc.objects["Sun"].data.energy = 0
    dest.mkdir()
    passes(sc, dest)
    sc.render.filepath = str(dest / "sky.png")
    bpy.ops.render.render(write_still=True, scene=sc.name)
    for label in ("Depth", "Image"):
        (path,) = dest.glob(f"*{label}*.exr")
        image = bpy.data.images.load(str(path))
        data = np.empty(len(image.pixels), "f")
        image.pixels.foreach_get(data)
        raw = data.reshape(HEIGHT, WIDTH, -1)[::-1]
        if not np.isfinite(raw).all():
            raise ValueError("Non-finite pixels")
        if label == "Depth":
            depth = np.load(folder / "coldDepth.npy")
            if not np.allclose(raw[..., 0], depth, rtol=1e-5, atol=1e-4):
                raise ValueError("Mismatched street depth")
        else:
            cold = np.load(folder / "coldImage.npy")
            # Include the difference in indirect fill. Never subtract more
            # than the cold response or brighten a pixel because of noise.
            solar = np.clip(cold - raw[..., :3], 0, np.maximum(0, cold))
            np.save(dest / "sun.npy", solar)
            print("Sun", h, float(solar.mean()), float(solar.max()), flush=True)


if __name__ == "__main__":
    folder, street, junction, motion, height = sys.argv[sys.argv.index("--") + 1 :]
    sys.path.extend(
        str(Path(d).resolve(strict=True)) for d in (street, junction, motion)
    )
    render(Path(folder).resolve(strict=True), int(height))
