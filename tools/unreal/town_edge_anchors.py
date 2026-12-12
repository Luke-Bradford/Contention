"""Anchor check of the town-edge match camera (#719): the spire tip, the zebra crossing and the square's corners, as the game frame has them
against where the target has them, as a share of the frame (gate, provisional: anchors within 2%, corners within 3%).

    python tools/unreal/town_edge_anchors.py --run D:/Contention/work/719/r4 --out D:/Contention/work/719/r4/anchors.txt

Reads the id capture (town_edge_*_ids.png + ids.json) of a run_town_edge.ps1 run and tools/unreal/town_edge_plan.json. The church portal has no
object of its own in this pass (the facade is one wall): reported as not measured. Plain Python (numpy, Pillow)."""
import argparse
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "art"))
import match_report as mr  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run = pathlib.Path(a.run)
    plan = json.loads((HERE / "town_edge_plan.json").read_text(encoding="utf-8"))
    found = sorted(run.glob("*_ids.png"))
    if not found:
        raise SystemExit(f"no *_ids.png in {run}: run run_town_edge.ps1 (it ends with the id capture)")
    ids_png = found[0]
    ids = mr.load_rgb(ids_png)
    h, w = ids.shape[:2]
    scene = json.loads((run / "ids.json").read_text(encoding="utf-8"))
    fw, fh = plan["frame"]
    by_id = {o["id"]: o for o in plan["objects"]}
    lines = [f"anchors, frame {w} x {h}; offsets are game minus target as a share of the frame (x, y), larger of the two in the last column", ""]

    def mask(oid):
        return mr.id_mask(ids, tuple(scene[oid]))

    def report(name, game_xy, target_xy, gate):
        dx, dy = (game_xy[0] - target_xy[0] * w / fw) / w, (game_xy[1] - target_xy[1] * h / fh) / h
        worst = max(abs(dx), abs(dy))
        lines.append(f"{name:<22} game ({game_xy[0]:7.1f}, {game_xy[1]:7.1f})  target ({target_xy[0] * w / fw:7.1f}, {target_xy[1] * h / fh:7.1f})  "
                     f"dx {100 * dx:+5.2f}%  dy {100 * dy:+5.2f}%  max {100 * worst:5.2f}%  gate {100 * gate:.0f}%  {'ok' if worst <= gate else 'OFF'}")

    m = mask("church_spire")
    ys, xs = np.nonzero(m)
    if len(xs):
        i = int(np.argmin(ys))
        report("spire tip", (float(xs[i]), float(ys[i])), (1351.0, 153.0), 0.02)
    else:
        lines.append("spire tip              not visible")
    if "zebra" in scene:
        zm = mask("zebra")
        if zm.any():
            ys, xs = np.nonzero(zm)
            tz = np.array(by_id["zebra"]["outline"])
            report("zebra crossing (centre)", (float(xs.mean()), float(ys.mean())), (float(tz[:, 0].mean()), float(tz[:, 1].mean())), 0.02)
    sq = by_id["square"]["outline"]
    sm = mask("square")
    if sm.any():
        ys, xs = np.nonzero(sm)
        pts = np.stack([xs, ys], axis=1).astype(float)
        # stray id pixels far from the registered square are other objects' edge blends: keep what is within 5% of the frame of its outline
        box = np.array(sq, float) * [w / fw, h / fh]
        lo, hi = box.min(axis=0) - [0.05 * w, 0.05 * h], box.max(axis=0) + [0.05 * w, 0.05 * h]
        pts = pts[np.all((pts >= lo) & (pts <= hi), axis=1)]
        # The square's four corners: vertices 1, 4 and 5 of its outline are corners in the open; the near corner (vertex 0) lies behind the
        # roof of house_yellow and the other vertices only split its edges, so neither can be read off the id capture.
        for k in (1, 4, 5):
            corner = sq[k]
            tx, ty = corner[0] * w / fw, corner[1] * h / fh
            # the game's corner: the square's pixel farthest along the direction from the square's centre to the target corner
            c = pts.mean(axis=0)
            d = np.array([tx, ty]) - c
            d /= np.linalg.norm(d) or 1.0
            j = int(np.argmax((pts - c) @ d))
            report(f"square corner {k}", (pts[j][0], pts[j][1]), (corner[0], corner[1]), 0.03)
    lines.append("square corner 0        hidden behind house_yellow: not measurable from this camera")
    lines.append("church portal          not measured: no object of its own in this pass (the facade is one wall)")
    text = "\n".join(lines) + "\n"
    pathlib.Path(a.out).write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
