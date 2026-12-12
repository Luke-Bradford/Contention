"""Whole-frame check of the town-edge match frame by depth tier (#748): luminance p5 / p50 / p95 (linear, Rec. 709) and mean saturation (HSV on sRGB), target against game.

    python tools/unreal/town_edge_tiers.py --game <town_edge_01_match.png> [--out tiers.txt]

The three tiers are the register's own (`tier`: near, mid, far). One label image is painted from the register's outlines, far first, then mid, then near, so a near
building covers the far things behind it; the same label image cuts both pictures, so both are measured over the same pixels. Pixels no outline covers (sky, the
space between) are in no tier. A report, no gate: the baseline the next issues are judged from. Plain Python (numpy, Pillow)."""
import argparse
import json
import pathlib

import numpy as np
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
TARGET = "D:/Contention/work/concept-city/town_edge_sun.png"
TIERS = ("near", "mid", "far")
SIZE = (1920, 1080)


def label_image(register):
    """An int image: 0 none, 1 far, 2 mid, 3 near; outlines scaled from the register's frame to SIZE."""
    k = SIZE[0] / register["frame"][0]
    lab = Image.new("L", SIZE, 0)
    d = ImageDraw.Draw(lab)
    for value, tier in ((1, "far"), (2, "mid"), (3, "near")):
        for o in register["objects"]:
            if o["tier"] == tier and o.get("outline"):
                d.polygon([(p[0] * k, p[1] * k) for p in o["outline"]], fill=value)
    return np.asarray(lab)


def linear(path):
    im = np.asarray(Image.open(path).convert("RGB").resize(SIZE, Image.LANCZOS), float) / 255
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    return im, lin @ np.array([0.2126, 0.7152, 0.0722])


def saturation(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    return np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)


def stats(path, lab):
    rgb, y = linear(path)
    s = saturation(rgb)
    out = {}
    for value, tier in ((3, "near"), (2, "mid"), (1, "far")):
        m = lab == value
        p5, p50, p95 = np.percentile(y[m], [5, 50, 95])
        out[tier] = (float(p5), float(p50), float(p95), float(s[m].mean()), int(m.sum()))
    return out


def report(game_path, register_path=HERE / "town_edge_plan.json"):
    register = json.loads(pathlib.Path(register_path).read_text(encoding="utf-8"))
    lab = label_image(register)
    t, g = stats(TARGET, lab), stats(game_path, lab)
    lines = ["depth tier   | luminance p5 / p50 / p95 (linear)        | mean saturation | pixels", ""]
    for tier in TIERS:
        a, b = t[tier], g[tier]
        lines.append(f"{tier:<5} target | {a[0]:.4f} / {a[1]:.4f} / {a[2]:.4f}  (p95/p5 {a[2] / a[0]:5.1f}) | {a[3]:.3f}           | {a[4]}")
        lines.append(f"{tier:<5} game   | {b[0]:.4f} / {b[1]:.4f} / {b[2]:.4f}  (p95/p5 {b[2] / b[0]:5.1f}) | {b[3]:.3f}           |")
        lines.append(f"{tier:<5} game / target p50 {b[1] / a[1]:.2f}, saturation {b[3] / a[3]:.2f}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    text = report(a.game)
    print(text)
    if a.out:
        pathlib.Path(a.out).write_text(text + "\n", encoding="utf-8")
