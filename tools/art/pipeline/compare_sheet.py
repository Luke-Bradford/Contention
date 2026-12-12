"""Puts renders of an asset beside a reference image, with measured colour statistics (ADR-0012 compare loop).

    python tools/art/pipeline/compare_sheet.py --ref D:/Contention/tools/refs/concept.png --crop 60,90,400,350
        --render D:/Contention/work/479/v6/panel_block_a_rts.png --render D:/Contention/work/479/v6/panel_block_a_close.png
        --out D:/Contention/work/479/v6/compare.png

The numbers guide the work and never replace looking: mean luminance, mean saturation and the share of
near-black pixels, for the reference crop and for each render. Needs Pillow. Writes only to --out.
"""
from __future__ import annotations

import argparse
import colorsys
import pathlib

from PIL import Image, ImageDraw

HEIGHT = 540   # every panel of the sheet is scaled to this height


def stats(img: Image.Image) -> dict:
    small = img.convert("RGB").resize((96, 54))
    lum = sat = dark = 0.0
    raw = small.tobytes()
    px = [raw[i:i + 3] for i in range(0, len(raw), 3)]
    for r, g, b in px:
        _, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        lum += l
        sat += s
        dark += l < 0.12
    n = float(len(px))
    return {"luminance": lum / n, "saturation": sat / n, "dark_share": dark / n}


def fit(img: Image.Image) -> Image.Image:
    return img.convert("RGB").resize((round(img.width * HEIGHT / img.height), HEIGHT), Image.Resampling.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", type=pathlib.Path, required=True)
    ap.add_argument("--crop", default="", help="left,top,right,bottom in reference pixels")
    ap.add_argument("--render", type=pathlib.Path, action="append", required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args()
    ref = Image.open(a.ref)
    if a.crop:
        box = tuple(int(v) for v in a.crop.split(","))
        if len(box) != 4 or not (0 <= box[0] < box[2] <= ref.width and 0 <= box[1] < box[3] <= ref.height):
            raise SystemExit(f"--crop {a.crop}: want left,top,right,bottom inside {ref.width}x{ref.height}")
        ref = ref.crop(box)
    panels = [("reference", fit(ref))] + [(p.stem, fit(Image.open(p))) for p in a.render]
    width = sum(img.width for _, img in panels) + 8 * (len(panels) - 1)
    sheet = Image.new("RGB", (width, HEIGHT + 44), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    x = 0
    base = stats(panels[0][1])
    for name, img in panels:
        sheet.paste(img, (x, 0))
        s = stats(img)
        line = f"{name}  lum {s['luminance']:.2f}  sat {s['saturation']:.2f}  dark {s['dark_share']:.0%}"
        draw.text((x + 6, HEIGHT + 6), line, fill=(230, 230, 230))
        if name != "reference":
            delta = (f"vs ref: lum {s['luminance'] - base['luminance']:+.2f}  "
                     f"sat {s['saturation'] - base['saturation']:+.2f}  dark {s['dark_share'] - base['dark_share']:+.0%}")
            draw.text((x + 6, HEIGHT + 24), delta, fill=(160, 200, 255))
        print(line)
        x += img.width + 8
    a.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
