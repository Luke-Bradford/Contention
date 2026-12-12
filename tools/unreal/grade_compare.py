"""Measure a game screenshot's grade against a reference image (#462): brightness, contrast, saturation and colour
cast per zone of the frame, as numbers, so the overcast look is matched by measurement and not by eye alone.

  python tools/unreal/grade_compare.py --ref D:/Contention/tools/refs/2026-12-07_codex_street_rts.png --shot shot.png
      [--side side_by_side.png] [--json stats.json] [--crop-top 0]

Zones are horizontal bands of the frame, which is what an oblique RTS view gives: `far` (top fifth: sky, haze and
distant buildings), `mid` (the next two fifths) and `near` (the bottom two fifths: street and ground), plus `all`.
Per zone, on display values (sRGB 0..1, as the eye sees the screenshot):
  luma        mean Rec.709 luma                      p05 / p50 / p95   its percentiles (black point, midtone, white point)
  sat         mean HSV saturation                    cast_rb           mean R - B (above 0 warm, below 0 cool)
  shadow_rb / light_rb   the same cast in the darkest and the brightest quarter of the zone (split toning)
A metric passes when the shot is within the tolerance of the reference (TOLERANCE below). The two frames never show
the same things, so a zone can legitimately differ where its content does (a red roof in one, none in the other):
the table says where, the reader says why. Exit code 0 when everything passes, 1 when a metric is off, 2 when an image
cannot be measured (unreadable, or too small to have zones).

--side writes both images side by side at the same height (reference left) for the visible-gap review.
--crop-top drops that many pixel rows from the top of the shot first (a HUD bar).
Needs numpy and Pillow. Not an Unreal script: plain Python.
"""
import argparse
import json
import sys

import numpy as np
from PIL import Image

ZONES = {"far": (0.0, 0.2), "mid": (0.2, 0.6), "near": (0.6, 1.0), "all": (0.0, 1.0)}
TOLERANCE = {"luma": 0.04, "p05": 0.04, "p50": 0.05, "p95": 0.06, "sat": 0.035, "cast_rb": 0.02,
             "shadow_rb": 0.025, "light_rb": 0.025}


MIN_SIDE = 64  # pixels: below this a zone has too few rows for percentiles to mean anything


def load(path, crop_top=0):
    try:
        img = Image.open(path).convert("RGB")
    except OSError as e:
        print(f"grade_compare: cannot read {path}: {e}", file=sys.stderr)
        sys.exit(2)
    if crop_top < 0 or crop_top >= img.height:
        print(f"grade_compare: --crop-top {crop_top} leaves nothing of {path} ({img.height} rows)", file=sys.stderr)
        sys.exit(2)
    if crop_top:
        img = img.crop((0, crop_top, img.width, img.height))
    if img.width < MIN_SIDE or img.height < MIN_SIDE:
        print(f"grade_compare: {path} is {img.width}x{img.height} after cropping; need at least {MIN_SIDE}x{MIN_SIDE}",
              file=sys.stderr)
        sys.exit(2)
    return img


def zone_stats(rgb):
    """rgb: float array (h, w, 3) in 0..1."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi = rgb.max(axis=-1)
    lo = rgb.min(axis=-1)
    sat = np.where(hi > 1e-4, (hi - lo) / np.maximum(hi, 1e-4), 0.0)
    p05, p25, p50, p75, p95 = np.percentile(luma, [5, 25, 50, 75, 95])
    rb = r - b
    dark = luma <= p25
    light = luma >= p75
    return {
        "luma": float(luma.mean()), "p05": float(p05), "p50": float(p50), "p95": float(p95),
        "sat": float(sat.mean()), "cast_rb": float(rb.mean()),
        "shadow_rb": float(rb[dark].mean()), "light_rb": float(rb[light].mean()),
    }


def measure(img):
    rgb = np.asarray(img, dtype=np.float32) / 255.0
    h = rgb.shape[0]
    return {name: zone_stats(rgb[int(a * h):int(b * h)]) for name, (a, b) in ZONES.items()}


def side_by_side(ref, shot, path):
    height = min(ref.height, shot.height, 1080)
    parts = [im.resize((round(im.width * height / im.height), height), Image.LANCZOS) for im in (ref, shot)]
    out = Image.new("RGB", (parts[0].width + parts[1].width + 8, height), (0, 0, 0))
    out.paste(parts[0], (0, 0))
    out.paste(parts[1], (parts[0].width + 8, 0))
    out.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ref", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--side")
    ap.add_argument("--json")
    ap.add_argument("--crop-top", type=int, default=0)
    args = ap.parse_args()
    ref = load(args.ref)
    shot = load(args.shot, args.crop_top)
    a, b = measure(ref), measure(shot)
    failed = 0
    print(f"{'zone':5} {'metric':10} {'ref':>7} {'shot':>7} {'delta':>7}  tol")
    for zone in ZONES:
        for metric, tol in TOLERANCE.items():
            d = b[zone][metric] - a[zone][metric]
            ok = abs(d) <= tol
            failed += 0 if ok else 1
            print(f"{zone:5} {metric:10} {a[zone][metric]:7.3f} {b[zone][metric]:7.3f} {d:+7.3f}  {tol:.3f} "
                  f"{'ok' if ok else 'OFF'}")
    total = len(ZONES) * len(TOLERANCE)
    print(f"{total - failed} of {total} within tolerance")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"ref": a, "shot": b, "tolerance": TOLERANCE, "failed": failed}, f, indent=1)
    if args.side:
        side_by_side(ref, shot, args.side)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
