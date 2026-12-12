"""Lit-to-shaded ratios of the town-edge target and of a game frame, on the same kinds of surface (#735, lead ruling).

    python tools/unreal/town_edge_ratios.py --game D:/Contention/work/735/final/town_edge_01_match.png [--out light_ratios.txt]

Each surface is a pair of 17 x 17 px patches (1920 x 1080 frame, the match camera) of the SAME surface, one in sun, one in shade; the ratio is the
median linear luminance of the lit patch over the shaded one. The target's patches were read off its own shadows (square paving under a tree and
under a lamp, a road under a building, a pale plaster wall, lit face against shaded face); the game's are in the game's shadows (one sun, so its
shadows fall elsewhere: a known departure). The gate is the game ratio within 20 % of the target's, per surface. The grey-card ratio is recorded elsewhere, not gated.
Plain Python (numpy, Pillow)."""
import argparse
import pathlib

import numpy as np
from PIL import Image

TARGET = "D:/Contention/work/concept-city/town_edge_sun.png"
HALF = 8
TOLERANCE = 0.20
# name: ((lit x, y), (shaded x, y)) per image, in 1920 x 1080 frame pixels
SURFACES = {
    "square paving, tree shadow": {"target": ((1280, 630), (1397, 575)), "game": ((1250, 600), (1330, 640))},
    "square paving, tree/lamp shadow": {"target": ((1200, 565), (1225, 528)), "game": ((1150, 640), (1070, 590))},
    "road, building shadow": {"target": ((633, 823), (683, 790)), "game": ((840, 490), (830, 520))},
    "pale plaster wall, lit face vs shaded face": {"target": ((1340, 860), (1240, 860)), "game": ((975, 780), (870, 780))},
}


def luminance(path):
    im = np.asarray(Image.open(path).convert("RGB").resize((1920, 1080)), float) / 255
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def patch(y_img, xy):
    x, y = xy
    return float(np.median(y_img[y - HALF:y + HALF + 1, x - HALF:x + HALF + 1]))


def ratios(path, which):
    y_img = luminance(path)
    return {n: (patch(y_img, s[which][0]), patch(y_img, s[which][1])) for n, s in SURFACES.items()}


AREAS = ("square", "avenue_carriageway_l", "avenue_carriageway_r", "avenue_tram")      # register surfaces whose whole area is compared
BLOCK = 12
LIT_PCT, SHADE_PCT = 85, 8


def blocks(y_img, mask):
    out = []
    for y in range(0, 1080 - BLOCK, BLOCK):
        for x in range(0, 1920 - BLOCK, BLOCK):
            if mask[y:y + BLOCK, x:x + BLOCK].mean() > 0.95:
                out.append(np.median(y_img[y:y + BLOCK, x:x + BLOCK]))
    return np.array(out)


def area_ratios(game_path, ids_path, scene_ids, register):
    """The second table: for a whole surface (the register's outline in the target, the id capture's pixels of the same object in the game), the 85th over the 8th percentile of
    12 px block medians. It does not depend on where a shadow falls; it includes texture and anything standing on the surface, the same in both pictures."""
    import json
    sys_path = pathlib.Path(__file__).resolve().parents[1] / "art"
    import sys
    sys.path.insert(0, str(sys_path))
    import match_report as mr
    from PIL import ImageDraw
    reg = json.loads(pathlib.Path(register).read_text(encoding="utf-8"))
    by = {o["id"]: o for o in reg["objects"]}
    sid = json.loads(pathlib.Path(scene_ids).read_text(encoding="utf-8"))
    ids = np.asarray(Image.open(ids_path).convert("RGB").resize((1920, 1080), Image.NEAREST))
    yt, yg = luminance(TARGET), luminance(game_path)
    k = 1920 / reg["frame"][0]
    lines = [f"whole surface: {LIT_PCT}th over {SHADE_PCT}th percentile of {BLOCK} px block medians (a second reading, no hand-picked patches)"]
    for n in AREAS:
        m = Image.new("L", (1920, 1080), 0)
        ImageDraw.Draw(m).polygon([(p[0] * k, p[1] * k) for p in by[n]["outline"]], fill=255)
        bt, bg = blocks(yt, np.asarray(m) > 0), blocks(yg, mr.id_mask(ids, sid[n]))
        if len(bt) < 20 or len(bg) < 20:
            lines.append(f"{n:<26} too few blocks (target {len(bt)}, game {len(bg)})")
            continue
        rt = np.percentile(bt, LIT_PCT) / np.percentile(bt, SHADE_PCT)
        rg = np.percentile(bg, LIT_PCT) / np.percentile(bg, SHADE_PCT)
        off = rg / rt - 1
        lines.append(f"{n:<26} target {np.percentile(bt, LIT_PCT):.3f}/{np.percentile(bt, SHADE_PCT):.3f} = {rt:.2f}   game {np.percentile(bg, LIT_PCT):.3f}/{np.percentile(bg, SHADE_PCT):.3f} = {rg:.2f}   {off:+.0%}  "
                     f"{'ok' if abs(off) <= TOLERANCE else 'MISS'}")
    return "\n".join(lines)


def report(game_path):
    t, g = ratios(TARGET, "target"), ratios(game_path, "game")
    lines = [f"lit-to-shaded ratio, same surface (patches {2 * HALF + 1} px, median linear luminance); gate: game within {TOLERANCE:.0%} of the target", ""]
    ok = True
    for n in SURFACES:
        rt, rg = t[n][0] / t[n][1], g[n][0] / g[n][1]
        off = rg / rt - 1
        hit = abs(off) <= TOLERANCE
        ok &= hit
        lines.append(f"{n:<46} target {t[n][0]:.4f}/{t[n][1]:.4f} = {rt:.2f}   game {g[n][0]:.4f}/{g[n][1]:.4f} = {rg:.2f}   {off:+.0%}  {'ok' if hit else 'MISS'}")
    lines.append("")
    lines.append("all within 20 %" if ok else "gate MISSED on at least one surface")
    return "\n".join(lines), ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--out")
    ap.add_argument("--ids", help="the id capture of the same run (for the whole-surface table)")
    ap.add_argument("--scene-ids")
    ap.add_argument("--register", default=str(pathlib.Path(__file__).resolve().parent / "town_edge_plan.json"))
    a = ap.parse_args()
    text, _ = report(a.game)
    if a.ids and a.scene_ids:
        text += "\n\n" + area_ratios(a.game, a.ids, a.scene_ids, a.register)
    print(text)
    if a.out:
        pathlib.Path(a.out).write_text(text + "\n", encoding="utf-8")
