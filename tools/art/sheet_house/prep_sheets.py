"""Prepare one house's image-model sheets for the Blender build (#743, #746): opening rectangles, glass masks, height maps.

  python tools/art/sheet_house/prep_sheets.py --spec tools/art/sheet_house/specs/house_yellow.json --gen D:/Contention/work/746/gen [--overlay]

Reads  <gen>/<id>/<sheet>/<sheet>.png  for the wall sheets `long` and `end` (and `roof`, `chimney`), writes next to each:
  <sheet>_height.png   local contrast, mid grey flat (bricks, plaster relief; dark cracks and glass read low)
  <sheet>_glass.png    white where the window glass is (rougher walls, shiny glass in the material)
and <gen>/<id>/openings.json: {"long": [[u0, v0, u1, v1], ...], "end": [...]} as shares of the sheet (v from the bottom) and
the plinth top per wall. Openings are found, not drawn by hand: the near-black glass panes (and the dark door) are grouped into one
rectangle per window, padded to take in the timber frame. `--overlay` writes <sheet>_openings.png so a human can check them.
Sheets wider than 2048 px are scaled down in place (the budget is 2048 on the long side). Pure Python + numpy + Pillow.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

MAX_SIDE = 2048
GLASS_LUM = 80            # sRGB luma below this is glass (or the dark door)
RED_MAX = 24              # red minus blue below this (sRGB): dark brick is redder than glass
PAD = 0.07                # frame width as a share of the glass box
MIN_W, MIN_H = 0.025, 0.05   # smallest opening as a share of the sheet width / height


def luma(a):
    return a @ np.array([0.2126, 0.7152, 0.0722])


def shifted_all(mask, r, op):
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            sh = np.roll(np.roll(mask, dy, 0), dx, 1)
            out = (out & sh) if op == "and" else (out | sh)
    return out


def opened(mask, r):
    """Binary opening with a square of radius r (erode, then dilate)."""
    return shifted_all(shifted_all(mask, r, "and"), r, "or")


def label(mask):
    """4-connected components of a boolean array, pure numpy/python (the mask is small)."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not lab[y, x]:
                n += 1
                stack = [(y, x)]
                lab[y, x] = n
                while stack:
                    cy, cx = stack.pop()
                    for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not lab[ny, nx]:
                            lab[ny, nx] = n
                            stack.append((ny, nx))
    return lab, n


def find_openings_at(lum, plinth_v, glass_lum, red=None):
    """[[u0, v0, u1, v1]] shares of the sheet (v from the bottom), one per window or door, left to right then top to bottom."""
    h, w = lum.shape
    s = max(1, w // 320)
    small = lum[: h // s * s, : w // s * s].reshape(h // s, s, w // s, s).min(axis=(1, 3)) < glass_lum
    if red is not None:                                   # glass is neutral black; dark brick is dark red
        small &= red[: h // s * s, : w // s * s].reshape(h // s, s, w // s, s).min(axis=(1, 3)) < RED_MAX
    small = opened(small, 2)                              # drop soot streaks and speckle: panes are blocks, not lines
    small[int(round((1 - plinth_v) * small.shape[0])):, :] = False        # the plinth can be as dark as glass
    # close the gaps between panes (glazing bars) with a dilation of about 1.6 % of the width
    r = max(1, int(round(0.016 * small.shape[1])))
    grown = small.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            grown |= np.roll(np.roll(small, dy, 0), dx, 1)
    lab, n = label(grown)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where((lab == i) & small)
        if len(xs) == 0:
            continue
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        bw, bh = (x1 - x0) / small.shape[1], (y1 - y0) / small.shape[0]
        if bw < MIN_W or bh < MIN_H or bw > 0.3 or bh > 0.6:
            continue
        if len(xs) / ((x1 - x0) * (y1 - y0)) < 0.45:     # soot streaks and shadows are ragged; panes fill their box
            continue
        px, py = PAD * (x1 - x0), PAD * (y1 - y0)
        u0, u1 = max(0.0, (x0 - px) / small.shape[1]), min(1.0, (x1 + px) / small.shape[1])
        v0, v1 = max(0.0, 1 - (y1 + py) / small.shape[0]), min(1.0, 1 - (y0 - py) / small.shape[0])
        if v0 <= plinth_v + 0.02:                        # a box standing on the plinth is a door: it runs down to the ground
            v0 = 0.0
        # (a window starts above the plinth: its sill is a hand's width up)
        out.append([round(u0, 4), round(v0, 4), round(u1, 4), round(v1, 4)])
    return out


def find_openings(lum, plinth_v, red=None):
    """Doors, then windows. A door is a tall dark box (brown, so the red test of the windows would miss it) standing on the plinth. Windows are
    found over a range of glass thresholds (streaky grey glass needs a higher one): a candidate from a later threshold is kept only if it
    overlaps nothing found before."""
    h, w = lum.shape
    found = []
    for t in (60, 75):
        for r in find_openings_at(lum, plinth_v, t, None):
            if r[1] <= plinth_v + 0.02 and brown(lum, red, r, t) and not any(overlap(r, q) > 0.3 for q in found):
                found.append(r)
    doors = list(found)
    for t in (38, 46, 55, 65, 75, 85):
        for r in find_openings_at(lum, plinth_v, t, red):
            if not any(overlap(r, q) > 0.3 for q in found):
                found.append(r)
    found = [r for r in found if r in doors or not any(overlap(r, q) > 0.3 for q in doors)]
    found.sort(key=lambda r_: (-round(r_[3] * 6), r_[0]))
    return found


def brown(lum, red, r, thr):
    """True when the dark pixels of the box are brown (a timber door) and not neutral black (glass)."""
    h, w = lum.shape
    sl = (slice(int((1 - r[3]) * h), int((1 - r[1]) * h)), slice(int(r[0] * w), int(r[2] * w)))
    dark = lum[sl] < thr
    return bool(dark.sum() > 50 and red[sl][dark].mean() > 12)


def overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return 0.0 if w <= 0 or h <= 0 else w * h / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def gable_lines(png):
    """(v_eave, v_apex) of a gable-end sheet: the wall and its triangle fill the image, the corners above the eaves are plain grey. The eave is
    where that grey stops on the left edge, the apex where it stops on the centre line; shares of the image height from the bottom."""
    a = np.asarray(Image.open(png).convert("RGB"), dtype=float)
    h, w, _ = a.shape
    ref = a[2:10, 2:10].mean(axis=(0, 1))
    grey = lambda px: bool((abs(px - ref) < 18).all())
    eave_row = next((y for y in range(h) if not grey(a[y, 1:4].mean(axis=0))), 0)
    apex_row = next((y for y in range(h) if not grey(a[y, w // 2 - 4:w // 2 + 4].mean(axis=0))), 0)
    return round(1 - eave_row / h, 4), round(1 - apex_row / h, 4)


def prep(png, rects, overlay):
    im = Image.open(png).convert("RGB")
    if max(im.size) > MAX_SIDE:
        k = MAX_SIDE / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        im.save(png)
    a = np.asarray(im, dtype=float)
    lum = luma(a)
    h, w = lum.shape
    glass = np.zeros((h, w), np.uint8)
    for u0, v0, u1, v1 in rects:
        if v0 == 0.0:                                     # a door: no glass shine
            continue
        x0, x1, y0, y1 = int(u0 * w), int(u1 * w), int((1 - v1) * h), int((1 - v0) * h)
        glass[y0:y1, x0:x1][lum[y0:y1, x0:x1] < GLASS_LUM + 15] = 255
    base = os.path.splitext(png)[0]
    Image.fromarray(glass).filter(ImageFilter.MaxFilter(3)).save(base + "_glass.png")
    blur = lambda r: np.asarray(Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), dtype=float)
    hgt = 128 + 2.2 * (lum - blur(max(2, w // 180))) + 0.25 * (lum - blur(max(8, w // 40)))
    hgt[glass > 0] -= 40
    Image.fromarray(np.clip(hgt, 0, 255).astype(np.uint8)).save(base + "_height.png")
    if overlay:
        o = im.copy()
        d = ImageDraw.Draw(o)
        for u0, v0, u1, v1 in rects:
            d.rectangle([u0 * w, (1 - v1) * h, u1 * w, (1 - v0) * h], outline=(0, 255, 0), width=4)
        o.save(base + "_openings.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--gen", required=True)
    ap.add_argument("--overlay", action="store_true")
    a = ap.parse_args()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    root = os.path.join(a.gen, spec["id"])
    plinth_v = spec["plinth_m"] / spec["eave"]
    result = {"plinth": plinth_v}
    for name in ("long", "end"):
        png = os.path.join(root, name, name + ".png")
        im = Image.open(png).convert("RGB")
        if max(im.size) > MAX_SIDE:
            k = MAX_SIDE / max(im.size)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
            im.save(png)
        if name == "end" and spec.get("ends") == "gable":
            continue                                        # the gable sheet is read below, with its own plinth and eave lines
        arr = np.asarray(im, dtype=float)
        rects = find_openings(luma(arr), plinth_v, arr[..., 0] - arr[..., 2])
        manual = spec.get("openings", {}).get(name)
        if manual is not None:                              # a reviewed override, when the finder is wrong for a sheet
            rects = manual
        result[name] = rects
        print(name, len(rects), "openings")
        prep(png, rects, a.overlay)
    if spec.get("ends") == "gable":
        png = os.path.join(root, "end", "end.png")
        v_eave, v_apex = gable_lines(png)
        # the image spans ground to apex: the plinth's share of it, and openings below the eave only (the triangle is drawn flat)
        gp = spec["plinth_m"] / spec["ridge"] * v_apex
        result["gable"] = {"v_eave": v_eave, "v_apex": v_apex, "plinth": round(gp, 4)}
        print("gable", result["gable"])
        arr = np.asarray(Image.open(png).convert("RGB"), dtype=float)
        result["end"] = find_openings(luma(arr), gp, arr[..., 0] - arr[..., 2])
        result["end"] = [r for r in result["end"] if r[3] <= v_eave + 0.02]
        prep(png, result["end"], a.overlay)
    for name in ("roof", "chimney"):
        png = os.path.join(root, name, name + ".png")
        if os.path.isfile(png):
            prep(png, [], a.overlay)
    with open(os.path.join(root, "openings.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()
