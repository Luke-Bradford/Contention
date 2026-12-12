"""Grey-card metering of the TownEdge light (#748): which console lines to run, and what the HDR dumps say.

    python town_edge_cards.py schedule            the CameraMatch / LightCards lines of the capture (run_town_edge_cards.ps1 reads them)
    python town_edge_cards.py measure <dir> [--out cards.txt] [--label text]
                                                  reads <dir>/p<n>_{sun,away}_{pre,base,normal}.exr and writes the table

Each place has a set of six 2 m cards (Contention.LightCards): reflectance 0.18 and 0.80, each facing up, facing the sun (vertical) and facing away from it
(vertical). A two-sided material flips the normal of a face seen from behind, so each card is metered from the side it faces: the up and sun-facing cards
from a camera on the sun side looking along the light, the away-facing cards from a camera on the other side. A card is found by its base colour (0.18 or
0.80, all three channels) and its world normal; its value is the median of the PreTonemapHDRColor luminance (Rec. 709) over the card's pixels after two
rings of erosion, so no edge, bloom halo or neighbour is in it. PreTonemapHDRColor is scene-linear and scaled by the fixed exposure: only ratios mean
anything across rigs, and the 18 % / 80 % pair proves the chain is linear (0.80 / 0.18 = 4.44, within 5 %; fog and bloom would pull it down).
Plain Python (numpy)."""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_tables as T  # noqa: E402

DISTANCE_M, HEIGHT_M, PITCH, HFOV = 23.0, 16.0, -35.0, 56.0
REFLECT = (0.18, 0.80)
LINEAR_TARGET, LINEAR_TOL = 0.80 / 0.18, 0.05


def eye(place, view):
    """Sim (x, y) of the camera for a place, and its engine yaw: `sun` looks along the light (camera on the sun side), `away` the other way."""
    yaw = T.SUN["yaw"] + (0.0 if view == "sun" else 180.0)
    psi = math.radians(yaw)
    return place[0] - DISTANCE_M * math.cos(psi), place[1] + DISTANCE_M * math.sin(psi), yaw      # engine y = -sim y


def schedule_lines():
    """(name, [console lines]) for every metering view: the cards at all places, then one camera per place and side."""
    flat = " ".join(f"{x:g} {y:g}" for x, y in T.CARD_PLACES)
    out = [("cards", [f"Contention.LightCards {flat}"])]
    for n, p in enumerate(T.CARD_PLACES):
        for view in ("sun", "away"):
            ex, ey, yaw = eye(p, view)
            out.append((f"p{n}_{view}", [f"Contention.CameraMatch {ex:.3f} {ey:.3f} {HEIGHT_M:g} {PITCH:g} {yaw:g} {HFOV:g}"]))
    return out


def luminance(img):
    return 0.2126 * img["R"] + 0.7152 * img["G"] + 0.0722 * img["B"]


def labels(mask):
    """4-connected components of a boolean mask: an int array (0 = none)."""
    out = np.zeros(mask.shape, np.int32)
    h, w = mask.shape
    count = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if out[y0, x0]:
            continue
        count += 1
        stack = [(y0, x0)]
        out[y0, x0] = count
        while stack:
            y, x = stack.pop()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not out[yy, xx]:
                    out[yy, xx] = count
                    stack.append((yy, xx))
    return out


def erode(mask, rings=2):
    for _ in range(rings):
        m = mask.copy()
        m[1:, :] &= mask[:-1, :]
        m[:-1, :] &= mask[1:, :]
        m[:, 1:] &= mask[:, :-1]
        m[:, :-1] &= mask[:, 1:]
        mask = m
    return mask


def decode(v):
    return 2.0 * v - 1.0      # WorldNormal buffer: n * 0.5 + 0.5


def meter_view(pre, base, normal, sun_h, rgb=None):
    """{(reflectance, facing, component): median luminance} for the cards of one view; the caller keeps the vertical card this camera faces and the up cards.
    With `rgb` (a dict) the same keys also get the median of each colour channel there, (R, G, B): the shade colour gate (#754) reads the blue-to-red ratio."""
    lum = luminance(pre)
    bh, bw = base["R"].shape
    lh, lw = lum.shape
    out = {}
    for r in REFLECT:
        m = (np.abs(base["R"] - r) < 0.012) & (np.abs(base["G"] - r) < 0.012) & (np.abs(base["B"] - r) < 0.012)
        lab = labels(m)
        for c in range(1, lab.max() + 1):
            comp = lab == c
            if comp.sum() < 400:
                continue
            comp = erode(comp)
            if comp.sum() < 100:
                continue
            ys, xs = np.nonzero(comp)
            n = np.array([np.median(decode(normal[k][comp])) for k in "RGB"])
            if n[2] > 0.9:
                facing = "up"
            elif abs(n[2]) < 0.3:
                # vertical: the engine's world normal; the horizontal part against the direction of the sun (towards it = sun-facing)
                facing = "sun" if (n[0] * -sun_h[0] + n[1] * -sun_h[1]) > 0 else "away"
            else:
                continue
            ly, lx = np.minimum(ys * lh // bh, lh - 1), np.minimum(xs * lw // bw, lw - 1)
            out[(r, facing, c)] = float(np.median(lum[ly, lx]))
            if rgb is not None:
                rgb[(r, facing, c)] = tuple(float(np.median(pre[k][ly, lx])) for k in "RGB")
    return out


def shade_colour(away_rgb):
    """(median (R, G, B), B/R) of the away-facing 18 % card readings; a ValueError when there is none or its red is zero (a blue-to-red ratio of nothing)."""
    if not away_rgb:
        raise ValueError("no away-facing 18 % card was found to read the shade colour from")
    shade = np.median(np.array(away_rgb), axis=0)
    if shade[0] <= 0.0:
        raise ValueError("the away-facing 18 % card has no red value: no blue-to-red ratio")
    return shade, float(shade[2] / shade[0])


def measure(folder, label=""):
    from exr_read import read_exr
    sun_h = (math.cos(math.radians(T.SUN["yaw"])), math.sin(math.radians(T.SUN["yaw"])))
    rows, lines, away_rgb = [], [], []
    for n, p in enumerate(T.CARD_PLACES):
        vals = {}
        for view in ("sun", "away"):
            d = {k: read_exr(os.path.join(folder, f"p{n}_{view}_{k}.exr")) for k in ("pre", "base", "normal")}
            rgb = {}
            for (r, facing, comp), v in meter_view(d["pre"], d["base"], d["normal"], sun_h, rgb).items():
                if facing in ("up", view):          # the other side's vertical card is seen from behind: its flipped normal says nothing
                    vals.setdefault((r, facing), []).append(v)
                    if (r, facing) == (0.18, "away"):
                        away_rgb.append(rgb[(r, facing, comp)])
        want = {(r, f) for r in REFLECT for f in ("up", "sun", "away")}
        if want - set(vals):
            raise ValueError(f"place p{n} {p}: cards not found for {sorted(want - set(vals))} (a card in shadow, hidden or outside the frame?)")
        rows.append({k: float(np.median(v)) for k, v in vals.items()})
    lines.append(f"grey cards, TownEdge, scene-linear luminance (PreTonemapHDRColor, fixed EV {T.LIGHT['ev']}), median of eroded card pixels {label}".rstrip())
    lines.append("place (sim m)      up18      up80      sun18     sun80     away18    away80   | sun:away  up:away  sun:up  | 80/18 up  sun  away")
    for n, (p, r) in enumerate(zip(T.CARD_PLACES, rows)):
        g = lambda refl, f: r.get((refl, f), float("nan"))  # noqa: E731
        lin = [g(0.80, f) / g(0.18, f) for f in ("up", "sun", "away")]
        lines.append(f"p{n} ({p[0]:g}, {p[1]:g})   {g(0.18, 'up'):8.4f}  {g(0.80, 'up'):8.4f}  {g(0.18, 'sun'):8.4f}  {g(0.80, 'sun'):8.4f}  {g(0.18, 'away'):8.4f}  {g(0.80, 'away'):8.4f}"
                     f" | {g(0.18, 'sun') / g(0.18, 'away'):7.2f}  {g(0.18, 'up') / g(0.18, 'away'):7.2f}  {g(0.18, 'sun') / g(0.18, 'up'):6.2f} | "
                     + "  ".join(f"{x:5.2f}" for x in lin))
    allr = {k: [r[k] for r in rows if k in r] for k in rows[0]}
    med = {k: float(np.median(v)) for k, v in allr.items()}
    sa = med[(0.18, "sun")] / med[(0.18, "away")]
    ua = med[(0.18, "up")] / med[(0.18, "away")]
    su = med[(0.18, "sun")] / med[(0.18, "up")]
    lin_all = [med[(0.80, f)] / med[(0.18, f)] for f in ("up", "sun", "away")]
    ok = all(abs(x / LINEAR_TARGET - 1) <= LINEAR_TOL for x in lin_all)
    lines.append(f"median over places: sun-facing : away-facing {sa:.2f}   up : away {ua:.2f}   sun-facing : up {su:.2f}")
    lines.append(f"linearity (0.80 / 0.18 card, want {LINEAR_TARGET:.2f} +-5 %): up {lin_all[0]:.2f}, sun {lin_all[1]:.2f}, away {lin_all[2]:.2f} -> {'LINEAR' if ok else 'NOT LINEAR'}")
    # Shade colour (#754 gate 2): the away-facing 18 % card's blue-to-red ratio, scene-linear (a shaded face lit by the sky alone).
    shade, br = shade_colour(away_rgb)
    lines.append(f"away-facing 18 % card colour (linear R G B) {shade[0]:.4f} {shade[1]:.4f} {shade[2]:.4f}: B/R {br:.3f}")
    return lines, {"sun_away": sa, "up_away": ua, "sun_up": su, "linear": ok, "away_br": br, "up18": med[(0.18, "up")], "sun18": med[(0.18, "sun")], "away18": med[(0.18, "away")]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("schedule", "measure"))
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    if a.what == "schedule":
        for name, cmds in schedule_lines():
            print(name + "|" + ";".join(cmds))
    else:
        text, _ = measure(a.folder, a.label)
        print("\n".join(text))
        if a.out:
            open(a.out, "w", encoding="utf-8").write("\n".join(text) + "\n")
