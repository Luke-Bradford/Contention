"""Crown colour and leaf coverage of the register trees, target against game (#735).

    python tools/unreal/town_edge_tree_metrics.py --target T.png --game G.png --ids ids.png --scene-ids ids.json --out tree_numbers.txt [--trees t_church_2,...]

Per tree, inside its registered outline (1920 x 1080): mean sRGB colour and HSV saturation of the crown's pixels. In the game the crown pixels are the ones the
id capture paints in the tree's id colour (leaf cards by their alpha, and branches); in the target they are the pixels that look like foliage (saturation >= 0.22,
hue 20-75 degrees: ochre, gold, orange, olive), which is a stated estimate, because the target has no id image. Leaf coverage is those pixels over the outline's area.
The lead's tolerance: colour and saturation of the crown within the target crop's, coverage within 10 points. Plain Python (numpy, Pillow)."""
import argparse
import json
import pathlib

import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "art"))
import match_report as mr  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
SIX = ["t_church_2", "t_ll_gold", "t_house_2", "t_sq_3", "t_garden_1", "t_av_1"]
MORE = ["t_church_1", "t_sq_1", "t_sq_2", "t_house_1", "t_house_3", "t_garden_2"]
SAT_MIN, VAL_MIN = 0.30, 0.30
COLOUR_TOL = 0.06      # mean of each sRGB channel, 0..1
SAT_TOL = 0.10
COVER_TOL = 10.0       # points


def hsv_arrays(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, sat


def outline_mask(o, size, frame):
    k = size[0] / frame[0]
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon([(p[0] * k, p[1] * k) for p in o["outline"]], fill=255)
    return np.asarray(m) > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--scene-ids", required=True)
    ap.add_argument("--out")
    ap.add_argument("--trees", default=",".join(SIX + MORE))
    ap.add_argument("--register", default=str(HERE / "town_edge_plan.json"))
    a = ap.parse_args()
    reg = json.loads(pathlib.Path(a.register).read_text(encoding="utf-8"))
    by = {o["id"]: o for o in reg["objects"]}
    size = (1920, 1080)
    T = np.asarray(Image.open(a.target).convert("RGB").resize(size, Image.LANCZOS), float) / 255
    G = np.asarray(Image.open(a.game).convert("RGB").resize(size), float) / 255
    I = np.asarray(Image.open(a.ids).convert("RGB").resize(size, Image.NEAREST))
    sid = json.loads(pathlib.Path(a.scene_ids).read_text(encoding="utf-8"))
    th, ts = hsv_arrays(T)
    gh, gs = hsv_arrays(G)
    lines = ["tree           target rgb          sat   cover%   game rgb            sat   cover%   d rgb   d sat  d cover   verdict"]
    miss = 0
    for tid in a.trees.split(","):
        o = by.get(tid)
        if o is None or tid not in sid:
            lines.append(f"{tid:<14} not in the register or scene")
            continue
        m = outline_mask(o, size, reg["frame"])
        area = m.sum()
        tleaf = m & (ts >= SAT_MIN) & (T.max(-1) >= VAL_MIN) & (th >= 20) & (th <= 65)
        gleaf = m & (gs >= SAT_MIN) & (G.max(-1) >= VAL_MIN) & (gh >= 20) & (gh <= 65)
        gid = 100.0 * (m & mr.id_mask(I, sid[tid])).sum() / area
        if tleaf.sum() < 30 or gleaf.sum() < 30:
            lines.append(f"{tid:<14} too few crown pixels (target {tleaf.sum()}, game {gleaf.sum()})")
            miss += 1
            continue
        tc, gc = T[tleaf].mean(0), G[gleaf].mean(0)
        tsat, gsat = ts[tleaf].mean(), gs[gleaf].mean()
        tcov, gcov = 100.0 * tleaf.sum() / area, 100.0 * gleaf.sum() / area
        drgb = float(np.abs(tc - gc).max())
        ok = drgb <= COLOUR_TOL and abs(tsat - gsat) <= SAT_TOL and abs(tcov - gcov) <= COVER_TOL
        miss += not ok
        lines.append(f"{tid:<14} {tc[0]:.2f} {tc[1]:.2f} {tc[2]:.2f}   {tsat:.2f}  {tcov:5.1f}    {gc[0]:.2f} {gc[1]:.2f} {gc[2]:.2f}   {gsat:.2f}  {gcov:5.1f}   {drgb:.2f}   {gsat - tsat:+.2f}   {gcov - tcov:+5.1f}   {'ok' if ok else 'MISS'}   (id cover {gid:.1f}%)")
    lines.append("")
    lines.append(f"{miss} of {len(a.trees.split(','))} trees outside tolerance (colour {COLOUR_TOL} per channel, saturation {SAT_TOL}, coverage {COVER_TOL} points)")
    text = "\n".join(lines)
    print(text)
    if a.out:
        pathlib.Path(a.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
