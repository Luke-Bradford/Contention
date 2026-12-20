"""Validate all frames of a screening clip including the transition from 63 to 0."""

from pathlib import Path
from hashlib import sha256
import json
import sys

import numpy as np
from PIL import Image


def verify(folder):
    record = json.loads((folder / "screen.json").read_bytes())
    if record != json.loads(Path(__file__).with_name("bank_release.json").read_bytes()):
        raise ValueError("Wrong screening release")
    (row,) = record["effects"]
    files = (row["texture"], *row["data_linear"])
    if files != ("screen_smoke.png", "screen_smoke_rlt.png", "screen_smoke_bbf.png"):
        raise ValueError("Expected sRGB colour, then linear RLT and BBF")
    result = {}
    alpha = None
    for file in files:
        path = folder / "Textures" / file
        if sha256(path.read_bytes()).hexdigest() != record["sha256"][file]:
            raise ValueError("Bad texture " + file)
        with Image.open(path) as im:
            if im.mode != "RGBA" or im.size != (2048, 2048):
                raise ValueError(path)
            pixels = np.asarray(im)
        tiles = pixels.reshape(8, 256, 8, 256, 4).transpose(0, 2, 1, 3, 4).reshape(64, 256, 256, 4)
        values = tiles.astype("f") / 255.0
        if alpha is None:
            alpha = values[..., 3].copy()
            _, y, x = np.where(alpha > 0.01)
            if x.min() < 15 or x.max() > 240 or y.min() < 14 or y.max() > 246:
                raise ValueError("Outside the screen envelope")
            core = alpha > 0.5
            widths = core.sum(2).max(1)
            coverage = alpha.mean(axis=(1, 2))
            if widths.min() < 140 or coverage.min() < 0.18 or coverage.max() > 0.32:
                raise ValueError("Check opacity or reach")
            result["alpha"] = float(alpha.mean())
            result["extent"] = [int(v) for v in (x.min(), x.max(), y.min(), y.max())]
            encoded = values[..., :3]
            colour = np.where(encoded <= 0.04045, encoded / 12.92, ((encoded + 0.055) / 1.055) ** 2.4)
            result["linear_core_mean"] = colour[core].mean(0, dtype=np.float64).tolist()
            result["linear_core_std"] = colour[core].std(0, dtype=np.float64).tolist()
        else:
            if not np.array_equal(alpha, values[..., 3]):
                raise ValueError("Lighting and colour alphas differ")
            colour = values[..., :3]
        layer = colour * alpha[..., None]
        delta = np.abs(layer - np.roll(layer, 1, axis=0)).mean(axis=(1, 2, 3))
        # Check every step. A static or duplicated frame can hide behind an average.
        if delta.min() <= 0 or delta.max() > 1.7 * np.median(delta):
            raise ValueError("Unexpected pause or jump in " + file)
        result[file] = float(delta[0] / np.median(delta[1:]))
    return result


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
