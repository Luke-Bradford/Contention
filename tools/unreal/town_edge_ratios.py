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
# name: ((lit x, y), (shaded x, y)) per image, in 1920 x 1080 frame pixels. The target's are the lead's of #735. The game's were re-picked once (#748), on the frame
# of the measured sun direction, before any tuning round: for each, the darkest (shadow) and the brightest (sun) 17 px window of low texture inside the box of the
# named shadow / the sunlit surface beside it (boxes read off the frame by eye; the picks are in the lines below); they are not moved between rounds, so a round changes light and nothing else.
SURFACES = {
    "square paving, tree shadow": {"target": ((1280, 630), (1397, 575)), "game": ((1380, 603), (1434, 588))},
    "square paving, tree/lamp shadow": {"target": ((1200, 565), (1225, 528)), "game": ((1156, 514), (1224, 534))},
    "road, building shadow": {"target": ((633, 823), (683, 790)), "game": ((653, 922), (700, 840))},
}
# Faces and roof planes (#748): the median linear luminance over a polygon of one lit and one shaded face of the same kind, in the target and in the game. The walls:
# the east gable (lit) against the south front (shaded) of a plaster house, as the lead's pale-plaster pair was; the roofs: a lit plane against a shaded plane of one
# roof, on two houses. A polygon, not a 17 px patch: the faces are small and full of windows, and a median over the face does not care where a window falls.
FACES = {
    "pale plaster wall, lit gable vs shaded front": {"target": ([(1310, 850), (1362, 850), (1362, 925), (1310, 925)], [(1090, 820), (1295, 880), (1295, 935), (1090, 895)]),
                                                     "game": ([(990, 745), (1070, 745), (1070, 788), (990, 788)], [(836, 764), (974, 809), (974, 842), (836, 826)])},
    "roof, hipped house, lit plane vs shaded plane": {"target": ([(1305, 825), (1360, 838), (1315, 865)], [(1110, 785), (1245, 765), (1275, 845), (1135, 812)]),
                                                      "game": ([(1285, 760), (1370, 815), (1310, 870)], [(1115, 815), (1255, 760), (1275, 880), (1160, 850)])},
    "roof, terrace house, lit plane vs shaded plane": {"target": ([(850, 975), (960, 995), (900, 1050)], [(705, 935), (840, 925), (840, 990), (705, 1010)]),
                                                       "game": ([(905, 935), (990, 930), (960, 1000)], [(790, 985), (850, 965), (870, 1030), (800, 1050)])},
}


def luminance(path):
    im = np.asarray(Image.open(path).convert("RGB").resize((1920, 1080)), float) / 255
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def patch(y_img, xy):
    x, y = xy
    return float(np.median(y_img[y - HALF:y + HALF + 1, x - HALF:x + HALF + 1]))


def face(y_img, polygon):
    from PIL import ImageDraw
    m = Image.new("L", (1920, 1080), 0)
    ImageDraw.Draw(m).polygon(polygon, fill=255)
    return float(np.median(y_img[np.asarray(m) > 0]))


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
    lines = [f"lit-to-shaded ratio, same surface (patches {2 * HALF + 1} px, median linear luminance of the PNG; faces: median over a polygon); gate: game within {TOLERANCE:.0%} of the target", ""]
    ok = True
    for n in SURFACES:
        rt, rg = t[n][0] / t[n][1], g[n][0] / g[n][1]
        off = rg / rt - 1
        hit = abs(off) <= TOLERANCE
        ok &= hit
        lines.append(f"{n:<48} target {t[n][0]:.4f}/{t[n][1]:.4f} = {rt:.2f}   game {g[n][0]:.4f}/{g[n][1]:.4f} = {rg:.2f}   {off:+.0%}  {'ok' if hit else 'MISS'}")
    yt, yg = luminance(TARGET), luminance(game_path)
    for n, f in FACES.items():
        tl, ts, gl, gs = face(yt, f["target"][0]), face(yt, f["target"][1]), face(yg, f["game"][0]), face(yg, f["game"][1])
        rt, rg = tl / ts, gl / gs
        off = rg / rt - 1
        hit = abs(off) <= TOLERANCE
        ok &= hit
        lines.append(f"{n:<48} target {tl:.4f}/{ts:.4f} = {rt:.2f}   game {gl:.4f}/{gs:.4f} = {rg:.2f}   {off:+.0%}  {'ok' if hit else 'MISS'}")
    lines.append("")
    lines.append("all within 20 %: GATE PASSED" if ok else "gate MISSED on at least one surface")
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
