"""The town-edge evidence sheet (#719): concept | game from the match camera, then the 150 m game view, in one picture, plus the
50% overlay. tools/art/match_report.py writes the blur pair, outlines, tables and the drag-slider pair; this adds the pieces it does not:

    python tools/unreal/town_edge_sheet.py --target D:/Contention/work/concept-city/town_edge_sun.png --run D:/Contention/work/719/r1 --out D:/Contention/work/719/r1

--run is the folder run_town_edge.ps1 wrote (town_edge_01_match.png, town_edge_02_game_150m.png ...); writes
sheet.png (target | match frame, above the 150 m, 90 m and 40 m game views) and overlay.png (target at 50% over the match frame).
Plain Python (Pillow, and numpy through match_report)."""
import argparse
import pathlib
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "art"))
import match_report as mr  # noqa: E402


def find(run: pathlib.Path, tail: str) -> pathlib.Path:
    hits = sorted(run.glob(f"*_{tail}.png"))
    if not hits:
        raise SystemExit(f"no *_{tail}.png in {run}")
    return hits[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run, out = pathlib.Path(a.run), pathlib.Path(a.out)
    match = mr.load_rgb(find(run, "match"))
    target = mr.resize_rgb(mr.load_rgb(a.target), (match.shape[1], match.shape[0]))
    Image.fromarray(mr.overlay_image(target, match, 0.5)).save(out / "overlay.png")
    w = 960
    h = round(w * match.shape[0] / match.shape[1])
    tiles = [("concept (look-only)", target), ("game, match camera", match)]
    for name in ("game_150m", "game_90m", "game_40m"):
        try:
            tiles.append((name.replace("_", " "), mr.load_rgb(find(run, name))))
        except SystemExit:
            pass
    rows = (len(tiles) + 1) // 2
    sheet = Image.new("RGB", (2 * w, rows * (h + 16)), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for i, (label, img) in enumerate(tiles):
        x, y = (i % 2) * w, (i // 2) * (h + 16)
        sheet.paste(Image.fromarray(img).resize((w, h), Image.LANCZOS), (x, y + 16))
        draw.text((x + 4, y + 2), label, fill=(230, 230, 230))
    sheet.save(out / "sheet.png")
    print("wrote", out / "sheet.png", out / "overlay.png")


if __name__ == "__main__":
    main()
