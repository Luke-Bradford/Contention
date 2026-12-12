"""Normal maps for the sheet-method house (#744) from its height sheets.

  python tools/unreal/sheet_house_maps.py --heights front=<png> gable=<png> roof=<png> chimney=<png> --out <folder>

The sheets of #743 come with a height map each (the sheet's local contrast, mid grey flat); the glTF export carries no height, so the
engine gets a DirectX tangent-space normal map per sheet, written to `<out>/<name>_n.png`. `depth_m` is how far a full black-to-white
height swing stands out of the surface, `width_m` the metres the sheet is wide (a pixel's size in the slope). Pure Python (Pillow, numpy); no engine.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageFilter

# name: (sheet width in metres, full-swing relief in metres)
SHEETS = {"front": (11.6, 0.022), "gable": (8.4, 0.022), "roof": (11.6, 0.035), "chimney": (1.0, 0.012)}


def normal_from_height(path, width_m, depth_m, blur=1.2):
    img = Image.open(path).convert("L").filter(ImageFilter.GaussianBlur(blur))
    h = np.asarray(img, dtype=np.float64) / 255.0 * depth_m
    px = width_m / h.shape[1]
    dx = np.gradient(h, axis=1) / px
    dr = np.gradient(h, axis=0) / px          # per image row, rows run downwards
    n = np.stack([-dx, -dr, np.ones_like(h)], axis=-1)    # DirectX: green points down the image
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return Image.fromarray(np.clip((n * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


RELIEF_M = {"long": 0.03, "end": 0.03, "roof": 0.04, "chimney": 0.012}      # full-swing relief per sheet kind (#746 houses; a spec's "relief_m" overrides)


def spec_jobs(spec_path, gen):
    """(name, height png, width_m, depth_m) for one house spec (tools/art/sheet_house/specs/<id>.json) and the folder its sheets are in."""
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    relief = {**RELIEF_M, **spec.get("relief_m", {})}
    jobs = []
    for name, (width, _height) in spec["sheet_m"].items():
        jobs.append((name, os.path.join(gen, spec["id"], name, f"{name}_height.png"), width, relief[name]))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heights", nargs="*", default=[], help="name=path pairs, names from SHEETS")
    ap.add_argument("--spec", help="a house spec (tools/art/sheet_house/specs/*.json): every sheet of the house, with --gen")
    ap.add_argument("--gen", help="folder holding <id>/<sheet>/<sheet>_height.png")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.spec:
        if not a.gen:
            raise SystemExit("--spec needs --gen")
        for name, path, width, depth in spec_jobs(a.spec, a.gen):
            if not os.path.isfile(path):
                raise SystemExit(f"no height map {path}: run tools/art/sheet_house/prep_sheets.py first")
            out = os.path.join(a.out, f"{name}_n.png")
            normal_from_height(path, width, depth).save(out)
            print(out)
    for pair in a.heights:
        name, sep, path = pair.partition("=")
        if not sep or name not in SHEETS:
            raise SystemExit(f"bad --heights entry {pair!r}: expected name=path with name one of {sorted(SHEETS)}")
        width, depth = SHEETS[name]
        out = os.path.join(a.out, f"{name}_n.png")
        normal_from_height(path, width, depth).save(out)
        print(out)


if __name__ == "__main__":
    main()
