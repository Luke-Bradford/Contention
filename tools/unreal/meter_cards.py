"""Grey-card luminance from the overhead HDR dumps of run_705_meter.ps1 (#705).

usage: python meter_cards.py <dir> <name> [<name> ...]   (reads <dir>/<name>_pre.exr and <dir>/<name>_base.exr)
A card is the set of pixels whose base colour is the 0.18 grey (r = g = b, 0.168-0.192 linear); the left half of the frame is card
A (open ground), the right half card B (sun blocked). Luminance is Rec. 709 of the pre-tonemap colour, which is exposed
(scene units x the fixed EV), so only the ratio means anything across presets."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exr_read  # noqa: E402


def luminance(img):
    return 0.2126 * img["R"] + 0.7152 * img["G"] + 0.0722 * img["B"]


def card_mask(base):
    r, g, b = base["R"], base["G"], base["B"]
    return (np.abs(r - 0.18) < 0.012) & (np.abs(g - 0.18) < 0.012) & (np.abs(b - 0.18) < 0.012)


def measure(pre, base):
    lum = luminance(pre)
    mask = card_mask(base)
    # The buffer targets are written at the render resolution (screen percentage), the pre-tonemap colour at the output's:
    # map each card pixel of the buffer to the same place in the colour image.
    bh, bw = mask.shape
    lh, lw = lum.shape
    ys, xs = np.nonzero(mask)
    ly = np.minimum((ys * lh // bh), lh - 1)
    lx = np.minimum((xs * lw // bw), lw - 1)
    values = lum[ly, lx]
    left_sel, right_sel = xs < bw // 2, xs >= bw // 2
    if left_sel.sum() < 20 or right_sel.sum() < 20:
        raise ValueError(f"cards not found (pixels: {left_sel.sum()} left, {right_sel.sum()} right)")
    a, b = float(np.median(values[left_sel])), float(np.median(values[right_sel]))
    chroma = [float(np.median(pre[c][ly, lx][left_sel])) for c in "RGB"]
    print(f"  open card r:g:b = {chroma[0]:.4f} : {chroma[1]:.4f} : {chroma[2]:.4f} (b/r {chroma[2] / max(chroma[0], 1e-9):.2f})")
    return a, b, (a / b if b else float("inf")), int(left_sel.sum()), int(right_sel.sum())


if __name__ == "__main__":
    folder = sys.argv[1]
    for name in sys.argv[2:]:
        pre = exr_read.read_exr(os.path.join(folder, f"{name}_pre.exr"))
        base = exr_read.read_exr(os.path.join(folder, f"{name}_base.exr"))
        a, b, ratio, na, nb = measure(pre, base)
        print(f"{name}: open {a:.5f} blocked {b:.5f} ratio {ratio:.2f} (card pixels {na}, {nb})")
