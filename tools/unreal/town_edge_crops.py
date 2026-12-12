"""Building crops of the eleven buildings of #737 (and any other register ids): each building's target crop beside the game's, same framing.

  python tools/unreal/town_edge_crops.py --target D:/Contention/work/concept-city/town_edge_sun.png --game <match frame.png> --out <folder> [--ids a,b,...]

Writes `<out>/crop_<id>.png` (target | game at match-camera size, then the same at 2x) and `<out>/building_crops.png` (all rows), plus
`<out>/crop_numbers.txt`: mean sRGB of a 25 x 25 px patch at the register's wall and roof sample points, target against game. With no --game only
the target half is written (used to write the specs). Pure Python (Pillow, numpy); no engine. The target is look-only: these crops are for reading.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "town_edge_plan.json")
ELEVEN = ["house_sw", "house_yellow", "house_green", "house_brick_r", "house_green_r", "house_brown_r", "house_bottom_r", "shop_row", "church", "hall_a", "hall_b_brick"]
GROUPS = {"shop_row": ["shop_a", "shop_b", "shop_c", "shop_d"], "church": ["church_nave", "church_tower", "church_spire"]}
MATCH = (1920, 1080)


def load_objects(path=PLAN):
    with open(path, encoding="utf-8") as f:
        plan = json.load(f)
    return {o["id"]: o for o in plan["objects"]}, plan["frame"]


def bbox_of(ids, objs, margin=14):
    pts = [p for i in ids for p in objs[i]["outline"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)


def crop(img, box, scale):
    """box in target pixels; img may be the target (1672 x 941) or a match frame (1920 x 1080): the box is scaled to the image."""
    sx = img.width / TARGET_SIZE[0]
    b = [int(round(v * sx)) for v in box]
    b = [max(0, b[0]), max(0, b[1]), min(img.width, b[2]), min(img.height, b[3])]
    c = img.crop(b)
    f = MATCH[0] / TARGET_SIZE[0] * scale
    return c.resize((max(1, int(c.width * f / sx)), max(1, int(c.height * f / sx))), Image.LANCZOS)


def patch_mean(img, px, half=12):
    sx = img.width / TARGET_SIZE[0]
    x, y = int(px[0] * sx), int(px[1] * sx)
    a = np.asarray(img.convert("RGB"), dtype=np.float64)[max(0, y - half):y + half, max(0, x - half):x + half]
    return a.reshape(-1, 3).mean(axis=0)


TARGET_SIZE = (1672, 941)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="D:/Contention/work/concept-city/town_edge_sun.png")
    ap.add_argument("--game")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", default=",".join(ELEVEN))
    a = ap.parse_args()
    objs, _frame = load_objects()
    tgt = Image.open(a.target).convert("RGB")
    game = Image.open(a.game).convert("RGB") if a.game else None
    os.makedirs(a.out, exist_ok=True)
    rows, lines = [], ["id | wall target | wall game | roof target | roof game (mean sRGB of a 25 px patch at the register's sample points)"]
    for bid in a.ids.split(","):
        ids = GROUPS.get(bid, [bid])
        box = bbox_of(ids, objs)
        tiles = []
        for scale in (1, 2):
            pair = [crop(tgt, box, scale)] + ([crop(game, box, scale)] if game else [])
            w = sum(p.width for p in pair) + 6 * (len(pair) - 1)
            row = Image.new("RGB", (w, max(p.height for p in pair)), (24, 24, 24))
            x = 0
            for p in pair:
                row.paste(p, (x, 0))
                x += p.width + 6
            tiles.append(row)
        sheet = Image.new("RGB", (max(t.width for t in tiles), sum(t.height for t in tiles) + 6), (24, 24, 24))
        sheet.paste(tiles[0], (0, 0))
        sheet.paste(tiles[1], (0, tiles[0].height + 6))
        sheet.save(os.path.join(a.out, f"crop_{bid}.png"))
        rows.append((bid, sheet))
        o = objs[ids[0]]
        if "wall_px" in o and game:
            wt, wg = patch_mean(tgt, o["wall_px"]), patch_mean(game, o["wall_px"])
            rt, rg = patch_mean(tgt, o["roof_px"]), patch_mean(game, o["roof_px"])
            f = lambda v: "(%3d,%3d,%3d)" % tuple(round(c) for c in v)
            lines.append(f"{bid:14s} {f(wt)} {f(wg)}  {f(rt)} {f(rg)}")
    with open(os.path.join(a.out, "crop_numbers.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    W = max(s.width for _, s in rows)
    H = sum(s.height + 22 for _, s in rows)
    big = Image.new("RGB", (W, H), (24, 24, 24))
    d, y = ImageDraw.Draw(big), 0
    for bid, s in rows:
        d.text((4, y + 4), bid + ("  (left target, right game; top 1x, bottom 2x)" if game else "  (target; top 1x, bottom 2x)"), fill=(255, 255, 255))
        big.paste(s, (0, y + 22))
        y += s.height + 22
    big.save(os.path.join(a.out, "building_crops.png"))


if __name__ == "__main__":
    main()
