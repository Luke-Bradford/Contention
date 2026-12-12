"""Six trees beside the target's, at the same size (#733): `tree_crops.png`.

    python tools/unreal/town_edge_tree_crops.py --target D:/Contention/work/concept-city/town_edge_sun.png --game D:/Contention/work/733/final/town_edge_01_match.png --out D:/Contention/work/733/final/tree_crops.png [--ids t_church_2,t_ll_gold,...]

For each register tree: the target's crop above, the game's crop below, both cut from the same pixel box of the match frame (centre of the registered crown, the crown's
size plus a margin) and enlarged by the same factor with nearest-neighbour, so a viewer compares leaf mass, openness, colour and branches like for like.
Plain Python (Pillow).
"""
import argparse
import json
import pathlib

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT = ["t_church_2", "t_ll_gold", "t_house_2", "t_sq_3", "t_garden_1", "t_av_1"]


def box_of(o, frame, margin=1.35):
    xs = [p[0] for p in o["outline"]]
    ys = [p[1] for p in o["outline"]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    half = max(max(xs) - min(xs), max(ys) - min(ys), 60) / 2 * margin
    return (cx - half, cy - half, cx + half, cy + half)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", default=",".join(DEFAULT))
    ap.add_argument("--register", default=str(HERE / "town_edge_plan.json"))
    ap.add_argument("--cell", type=int, default=300)
    a = ap.parse_args()
    reg = json.load(open(a.register, encoding="utf-8"))
    by_id = {o["id"]: o for o in reg["objects"]}
    game = Image.open(a.game).convert("RGB")
    target = Image.open(a.target).convert("RGB").resize(game.size, Image.LANCZOS)
    ids = a.ids.split(",")
    sheet = Image.new("RGB", (a.cell * len(ids), a.cell * 2 + 24), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    sx = game.width / reg["frame"][0]
    for i, tid in enumerate(ids):
        o = by_id[tid]
        box = tuple(v * sx for v in box_of(o, reg["frame"]))
        for row, img in enumerate((target, game)):
            c = img.crop(tuple(int(v) for v in box)).resize((a.cell, a.cell), Image.NEAREST)
            sheet.paste(c, (i * a.cell, row * a.cell + 24))
        d.text((i * a.cell + 4, 6), f"{tid}  (top: target, bottom: game)", fill=(255, 255, 255))
    sheet.save(a.out)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
