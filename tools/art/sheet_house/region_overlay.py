"""Draw a house spec's regions on the target and the game match frame, side by side, so the boxes can be checked by eye (#746).

  python tools/art/sheet_house/region_overlay.py --target <png> --game <png> --spec <spec.json> --out <png> [--pad 40]
"""
import argparse
import json

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pad", type=int, default=40)
    a = ap.parse_args()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    t, g = Image.open(a.target).convert("RGB"), Image.open(a.game).convert("RGB")
    k = g.width / t.width
    boxes = [r["box"] for r in spec["regions"].values()]
    x0, y0 = min(b[0] for b in boxes) - a.pad, min(b[1] for b in boxes) - a.pad
    x1, y1 = max(b[2] for b in boxes) + a.pad, max(b[3] for b in boxes) + a.pad
    # the crop is generous (the whole house): widen it to 2x the regions' hull
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, 260), max(y1 - y0, 200)
    crop = (int(cx - w), int(cy - h), int(cx + w), int(cy + h))
    outs = []
    for im, s, key in ((t, 1.0, "box"), (g, k, "game_box")):
        c = im.crop(tuple(int(v * s) for v in crop)).resize((2 * (crop[2] - crop[0]) * 1, 2 * (crop[3] - crop[1]) * 1), Image.LANCZOS)
        d = ImageDraw.Draw(c)
        for name, r in spec["regions"].items():
            bx = [int((v - crop[i % 2]) * 2) for i, v in enumerate(r.get(key, r["box"]))]
            d.rectangle(bx, outline=(0, 255, 0), width=2)
            d.text((bx[0] + 2, bx[1] + 2), name, fill=(255, 255, 0))
        outs.append(c)
    o = Image.new("RGB", (outs[0].width + outs[1].width + 8, outs[0].height))
    o.paste(outs[0], (0, 0))
    o.paste(outs[1], (outs[0].width + 8, 0))
    o.save(a.out)


if __name__ == "__main__":
    main()
