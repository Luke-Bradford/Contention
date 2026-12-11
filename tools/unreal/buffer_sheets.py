"""Sheets and roughness numbers from the buffer dumps of run_705_buffers.ps1 (#705).

usage: python buffer_sheets.py <dir> <name> [<name> ...]
For each name: <dir>/<name>_{beauty.png, BaseColor.exr, Roughness.exr, WorldNormal.exr} -> <dir>/buffer_<name>.jpg (beauty | base colour |
roughness | world normal, each at 960 x 540) and <dir>/roughness_<name>.txt: p5 / p50 / p95 of the roughness buffer over a wall crop and a
roof crop of the frame (fractions of the frame, so the crops follow the render resolution)."""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exr_read  # noqa: E402

GLASS_BELOW = 0.2
CROPS = {  # view -> {surface: (x0, y0, x1, y1) as fractions of the frame}
    "house2_obl": {"render wall": (0.33, 0.30, 0.74, 0.62), "clay roof": (0.34, 0.03, 0.78, 0.20)},
    "church_obl": {"render wall": (0.27, 0.12, 0.47, 0.50), "clay roof": (0.47, 0.01, 0.66, 0.12)},
}


def to_srgb(linear):
    a = np.clip(linear, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def stack(exr, channels="RGB"):
    return np.stack([exr[c] for c in channels], axis=-1)


def main(folder, names):
    for name in names:
        base = exr_read.read_exr(os.path.join(folder, f"{name}_BaseColor.exr"))
        rough = exr_read.read_exr(os.path.join(folder, f"{name}_Roughness.exr"))
        normal = exr_read.read_exr(os.path.join(folder, f"{name}_WorldNormal.exr"))
        beauty = Image.open(os.path.join(folder, f"{name}_beauty.png")).convert("RGB").resize((960, 540))
        tiles = [beauty]
        for arr in (to_srgb(stack(base)), np.repeat(rough["R"][..., None], 3, axis=-1), np.clip(stack(normal) * 0.5 + 0.5, 0, 1) if normal["R"].min() < 0 else np.clip(stack(normal), 0, 1)):
            tiles.append(Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).resize((960, 540)))
        sheet = Image.new("RGB", (1920, 1080))
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % 2) * 960, (i // 2) * 540))
        sheet.save(os.path.join(folder, f"buffer_{name}.jpg"), quality=88)
        view = name.rsplit("_", 1)[0]
        h, w = rough["R"].shape
        lines = [f"{name}: roughness buffer {w}x{h}"]
        for surface, (x0, y0, x1, y1) in CROPS.get(view, {}).items():
            c = rough["R"][int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
            kept = c[c > GLASS_BELOW]    # panes and cables (roughness under 0.2) are other surfaces: left out, and counted
            if kept.size == 0:
                lines.append(f"  {surface}: no pixels above {GLASS_BELOW} in the crop (wrong view or all glass)")
                continue
            p5, p50, p95 = np.percentile(kept, [5, 50, 95])
            lines.append(f"  {surface}: p5 {p5:.3f}  p50 {p50:.3f}  p95 {p95:.3f}  (p95-p5 {p95 - p5:.3f}; {kept.size} px, {c.size - kept.size} left out under {GLASS_BELOW})")
        with open(os.path.join(folder, f"roughness_{name}.txt"), "w") as f:
            f.write("\n".join(lines) + "\n")
        print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
