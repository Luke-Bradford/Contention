"""What the combat effects put on screen in a film, in pixels (#1344).

Film the same stretch twice with run_film.ps1 (the fixed step makes both runs step and draw the same battle), once as it is and once
with -NoShots (Contention.FxShots 0: no muzzle flashes, gun smoke, impacts, tracers or muzzle lights), then:

    python tools/unreal/film_diff.py D:/Contention/work/1344/after_40 D:/Contention/work/1344/after_40n [--sheet out.png]

Each frame pair is compared pixel by pixel: a pixel is changed when a colour channel differs by --threshold or more (0-255, default
24). Changed pixels are grouped on a 4 x 4 px grid into blobs (cells with --cell-px changed pixels or more, joined edge to edge); a
blob of --min-px changed pixels or more is a visible effect. Reported: the share of frames with at least one, the median number of
blobs and changed pixels a frame, and the largest blob's size. --sheet writes a 4 x 4 contact sheet of evenly spaced frames with the
changed pixels outlined in magenta, so a reader sees what was counted.

Other differences between the runs (a temporal filter or the exposure settling differently) count too:
compare a film against itself (both arguments the same folder) for a zero line, and read the sheet.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import deque
from pathlib import Path

CELL = 4


def changed_mask(a, b, threshold):
    import numpy as np

    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    return d >= threshold


def blobs(mask, cell_px, min_px):
    """Changed-pixel counts of the blobs in a mask (cells of CELL x CELL px with cell_px or more changed, joined edge to edge)."""
    import numpy as np

    h, w = mask.shape
    hc, wc = h // CELL, w // CELL
    counts = mask[: hc * CELL, : wc * CELL].reshape(hc, CELL, wc, CELL).sum(axis=(1, 3))
    hot = counts >= cell_px
    seen = np.zeros_like(hot)
    out = []
    for y, x in zip(*np.nonzero(hot)):
        if seen[y, x]:
            continue
        seen[y, x] = True
        total = 0
        q = deque([(y, x)])
        while q:
            cy, cx = q.popleft()
            total += int(counts[cy, cx])
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < hc and 0 <= nx < wc and hot[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if total >= min_px:
            out.append(total)
    return out


def summarise(per_frame):
    """per_frame: [(changed_px, [blob px, ...]), ...] -> the report's numbers."""
    n = len(per_frame)
    shown = [f for f in per_frame if f[1]]
    return {
        "frames": n,
        "shown": len(shown) / n if n else 0.0,
        "median_blobs": statistics.median(len(f[1]) for f in per_frame) if n else 0,
        "median_changed_px": statistics.median(f[0] for f in per_frame) if n else 0,
        "median_largest_px": statistics.median(max(f[1]) for f in shown) if shown else 0,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("film")
    ap.add_argument("plain", help="the same film made with -NoShots")
    ap.add_argument("--threshold", type=int, default=24)
    ap.add_argument("--cell-px", type=int, default=4)
    ap.add_argument("--min-px", type=int, default=12)
    ap.add_argument("--sheet", help="write a 4 x 4 sheet of frames with the changed pixels outlined")
    a = ap.parse_args(argv)
    import numpy as np
    from PIL import Image

    film, plain = Path(a.film), Path(a.plain)
    frames = sorted(film.glob("frame_*.png"))
    pairs = [(f, plain / f.name) for f in frames if (plain / f.name).exists()]
    if not pairs or len(pairs) != len(frames):
        print(f"{len(frames)} frames in {film}, {len(pairs)} with a pair in {plain}: film both the same stretch", file=sys.stderr)
        return 1
    per_frame, masks = [], {}
    pick = set(round(i * (len(pairs) - 1) / 15) for i in range(16))
    for i, (f, p) in enumerate(pairs):
        x, y = np.asarray(Image.open(f).convert("RGB")), np.asarray(Image.open(p).convert("RGB"))
        m = changed_mask(x, y, a.threshold)
        per_frame.append((int(m.sum()), blobs(m, a.cell_px, a.min_px)))
        if a.sheet and i in pick:
            masks[i] = (f, m)
    s = summarise(per_frame)
    print(
        f"effects on screen in {s['shown'] * 100:.1f} % of {s['frames']} frames (a blob of {a.min_px} px or more changed by "
        f"{a.threshold}/255); per frame median {s['median_blobs']} blobs, {s['median_changed_px']} px changed; largest blob "
        f"median {s['median_largest_px']} px"
    )
    if a.sheet:
        tiles = []
        for i in sorted(masks):
            f, m = masks[i]
            img = np.asarray(Image.open(f).convert("RGB")).copy()
            edge = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
            img[edge] = (255, 0, 255)
            tiles.append(Image.fromarray(img).resize((img.shape[1] // 2, img.shape[0] // 2)))
        tw, th = tiles[0].size
        sheet = Image.new("RGB", (tw * 4, th * 4))
        for k, t in enumerate(tiles):
            sheet.paste(t, ((k % 4) * tw, (k // 4) * th))
        sheet.save(a.sheet)
        print(f"sheet: {a.sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
