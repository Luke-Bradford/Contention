"""A canopy mask of a target frame, for reading where the crowns are (#733): colour segmentation, not a gate.

  python tools/art/canopy_mask.py --target D:/Contention/work/concept-city/town_edge_sun.png --register tools/unreal/town_edge_plan.json --out D:/Contention/work/733/canopy_mask.png

Foliage is warm yellow, orange, rust or olive green and strongly saturated; roofs, plaster and bare soil are close in hue, so the pixels of every registered
building, shop, vehicle and avenue outline are taken out first (they are the register's objects, so they are not canopy), and what is left is cleaned
with a median filter. It is a guide for drawing the register's canopy outlines and for stating the target's canopy share per depth band; the register's
outlines, drawn by hand, are what the match report measures against. Plain Python (numpy and Pillow).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def foliage(rgb: np.ndarray) -> np.ndarray:
    x = rgb.astype(np.float32) / 255.0
    mx, mn = x.max(-1), x.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    # hue family: yellow-orange-rust (r >= g > b) or olive green (g >= r > b), never blue-grey or neutral
    warm = (r >= g * 0.92) & (g > b * 1.25) & (b < mx * 0.62)
    olive = (g >= r) & (r > b * 1.15) & (b < mx * 0.7)
    return (warm | olive) & (sat > 0.38) & (mx > 0.20)


def mask_of(target: Image.Image, register: dict, exclude_classes=("building", "road", "vehicle", "people")) -> np.ndarray:
    rgb = np.asarray(target.convert("RGB"))
    h, w = rgb.shape[:2]
    m = foliage(rgb)
    sx, sy = w / register["frame"][0], h / register["frame"][1]
    ex = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(ex)
    for o in register["objects"]:
        if o["kind"] in ("building", "shop", "spire", "stack", "vehicle", "avenue_part", "rail", "person") or o["class"] in exclude_classes:
            d.polygon([(x * sx, y * sy) for x, y in o["outline"]], fill=255)
    m &= np.asarray(ex.filter(ImageFilter.MaxFilter(5))) == 0
    img = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7))
    return np.asarray(img) > 127


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--register", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = Image.open(a.target).convert("RGB")
    reg = json.load(open(a.register, encoding="utf-8"))
    m = mask_of(t, reg)
    over = np.asarray(t).copy()
    over[m] = (0.45 * over[m] + 0.55 * np.array([255, 0, 255])).astype(np.uint8)
    Image.fromarray(over).save(a.out)
    print(f"canopy {100 * m.mean():.1f}% of the frame")


if __name__ == "__main__":
    main()
