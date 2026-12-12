"""Mean sRGB of named wall and roof regions in the game's match frame against the same regions of the target (#746).

  python tools/art/sheet_house/measure_regions.py --target <png> --game <png> [--spec specs/house_x.json ...] [--apply] [--tol 0.08]

A spec's "regions" is {name: {"box": [x0, y0, x1, y1] in target pixels, "game_box": the same face in the game frame (target pixel units, default
= box; the houses do not land on exactly the same pixels), "sheet": "long"|"end"|"roof"}}. The game frame may be a different size from the
target (the boxes scale with it). A spec's "gain_tie" {sheet: other sheet} copies the other's gain with --apply (a face the match frame does not show). Prints per region the target mean, the game mean and the game/target ratio per channel, and whether all
three channels are within --tol. With --apply the owning sheet's per-channel gain in the spec is multiplied by (target/game)^gamma (an sRGB
ratio becomes a light ratio, so the step is damped by `gamma`, default 1.8), for the next engine run. The gain's hue stays within
--chroma-limit (default 0.10, 10 %) of the sheet's own: the colour of the game's shade (cool sky light, a light-rig matter) must not be fitted into
an albedo by tinting it. Exit code 1 when a region is outside, the channels that the limit keeps out are reported as OUT too.
"""
import argparse
import json
import sys

import numpy as np
from PIL import Image


def region_mean(img, box, scale_xy):
    sx, sy = scale_xy
    x0, y0, x1, y1 = [int(round(v)) for v in (box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy)]
    if not (0 <= x0 < x1 <= img.width and 0 <= y0 < y1 <= img.height):
        raise ValueError(f"region box {box} (pixels {x0},{y0},{x1},{y1}) is empty or not inside the {img.width} x {img.height} frame")
    a = np.asarray(img.convert("RGB"), dtype=float)[y0:y1, x0:x1]
    return a.reshape(-1, 3).mean(axis=0)


def chroma(rgb):
    """Spread of a mean colour relative to its brightness: (max - min) / mean."""
    return float((rgb.max() - rgb.min()) / max(1e-6, rgb.mean()))


def limit_chroma(gain, lim):
    """Same brightness (geometric mean), each channel within +-lim of it."""
    m = float(np.exp(np.log(gain).mean()))
    return m * np.clip(gain / m, 1.0 - lim, 1.0 + lim)


def measure(spec, target, game):
    tw, th = target.size
    gw, gh = game.size
    rows = {}
    for name, r in spec.get("regions", {}).items():
        t = region_mean(target, r["box"], (1.0, 1.0))
        g = region_mean(game, r.get("game_box", r["box"]), (gw / tw, gh / th))
        rows[name] = {"sheet": r["sheet"], "target": t, "game": g, "ratio": g / t}
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True)
    ap.add_argument("--game", required=True)
    ap.add_argument("--spec", nargs="+", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--tol", type=float, default=0.08)
    ap.add_argument("--gamma", type=float, default=1.8)
    ap.add_argument("--sat-gamma", type=float, default=1.0, help="damping of the saturation step (the chroma ratio's power)")
    ap.add_argument("--chroma-limit", type=float, default=0.10)
    a = ap.parse_args()
    target, game = Image.open(a.target), Image.open(a.game)
    bad = False
    for path in a.spec:
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
        rows = measure(spec, target, game)
        print(f"{spec['id']}")
        for name, r in rows.items():
            ok = bool((abs(r["ratio"] - 1.0) <= a.tol).all())
            bad |= not ok
            print(f"  {name:12s} target {r['target'].round().astype(int).tolist()} game {r['game'].round().astype(int).tolist()} "
                  f"ratio {[round(float(v), 3) for v in r['ratio']]} chroma t/g {chroma(r['target']):.2f}/{chroma(r['game']):.2f} {'OK' if ok else 'OUT'}  (sheet {r['sheet']})")
            if a.apply and not ok:
                if not (np.isfinite(r["ratio"]).all() and (r["ratio"] > 0).all()):
                    raise SystemExit(f"{spec['id']} {name}: ratio {r['ratio']} is not usable; spec not changed")
                gain = np.array(spec["gain"][r["sheet"]])
                spec["gain"][r["sheet"]] = [round(float(v), 4) for v in limit_chroma(gain * (1.0 / r["ratio"]) ** a.gamma, a.chroma_limit)]
                # saturation: the sheet's own colour is pulled towards grey (or pushed away) until the region's chroma matches the target's
                sat = spec.setdefault("sat", {}).get(r["sheet"], 1.0)
                k = chroma(r["target"]) / max(1e-6, chroma(r["game"]))
                spec["sat"][r["sheet"]] = round(float(np.clip(sat * k ** a.sat_gamma, 0.2, 2.0)), 4)
        if a.apply:
            for sheet, other in spec.get("gain_tie", {}).items():
                spec["gain"][sheet] = list(spec["gain"][other])
                spec.setdefault("sat", {})[sheet] = spec["sat"].get(other, 1.0)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(spec, f, indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
