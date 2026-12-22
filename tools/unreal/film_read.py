"""Readability of the shot effects in a film (#1344).

A film run with -Switches -ContentionFxRead logs one line per filmed frame (ContentionBattleView, "Film read: frame N: ..."): for the
muzzle flash, the muzzle smoke and the impact, how many effects show on screen and the largest one's size across in pixels; for
tracers, how many show and the longest and widest drawn streak; then the running spawn tallies. This script sums those lines:

    python tools/unreal/film_read.py D:/Contention/work/1344/before_80 [--min-px 4]

For each effect: the share of frames that show at least one (and at least one --min-px across or more), the median and largest size
when shown, and the frames each spawned effect is on screen on average (on-screen effect-frames over effects spawned in the film;
effects spawned off screen count too, so this is a floor). Pixels are the drawn quad's size: a flipbook tile holds its flame or puff
with a margin, so the visible flash is smaller than its quad.

A film with an HE burst in it (#1345) also gets one line per layer the burst itself draws (flash, dirt, chunks, ring, smoke): the first
and last frame it shows in and the largest box round all its particles on screen. The Niagara blast under them is not in the lines.
"""

from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

LINE = re.compile(
    r"Film read: frame (?P<frame>\d+): flash (?P<fn>\d+) (?P<fpx>[\d.]+) px; smoke (?P<sn>\d+) (?P<spx>[\d.]+) px; "
    r"impact (?P<in>\d+) (?P<ipx>[\d.]+) px; tracer (?P<tn>\d+) (?P<tlen>[\d.]+) x (?P<tw>[\d.]+) px; "
    r"spawned flashes (?P<sf>\d+), impacts (?P<si>\d+), tracers (?P<st>\d+)"
)

KINDS = ("flash", "smoke", "impact", "tracer")

BLAST_LAYERS = ("flash", "dirt", "chunks", "ring", "smoke")
BLAST = re.compile(r"; blast (?P<layer>" + "|".join(BLAST_LAYERS) + r") (?P<n>\d+) (?P<w>\d+) x (?P<h>\d+) px")


def parse(lines):
    """Frames (dicts) from the log lines, in frame order; a frame logged twice keeps its last line."""
    frames = {}
    for line in lines:
        m = LINE.search(line)
        if not m:
            continue
        g = m.groupdict()
        blast = {b["layer"]: (int(b["n"]), int(b["w"]), int(b["h"])) for b in BLAST.finditer(line)}
        frames[int(g["frame"])] = {
            "frame": int(g["frame"]),
            "blast": blast,
            "flash": (int(g["fn"]), float(g["fpx"])),
            "smoke": (int(g["sn"]), float(g["spx"])),
            "impact": (int(g["in"]), float(g["ipx"])),
            "tracer": (int(g["tn"]), float(g["tlen"])),
            "tracer_width": float(g["tw"]),
            # The game counts no smoke of its own: Muzzle lays one set of smoke with every flash it admits, so the flash tally is it.
            "spawned": {"flash": int(g["sf"]), "smoke": int(g["sf"]), "impact": int(g["si"]), "tracer": int(g["st"])},
        }
    return [frames[k] for k in sorted(frames)]


def summarise(frames, min_px=4.0):
    """Per effect: frames, shown (share), shown_big (share at min_px or more), median_px, max_px, frames_each."""
    out = {}
    if not frames:
        return out
    for kind in KINDS:
        shown = [f[kind] for f in frames if f[kind][0] > 0]
        sizes = [px for _, px in shown]
        big = [px for px in sizes if px >= min_px]
        spawned = frames[-1]["spawned"][kind] - frames[0]["spawned"][kind]
        on_screen = sum(n for n, _ in (f[kind] for f in frames))
        row = {
            "frames": len(frames),
            "shown": len(shown) / len(frames),
            "shown_big": len(big) / len(frames),
            "median_px": statistics.median(sizes) if sizes else 0.0,
            "max_px": max(sizes) if sizes else 0.0,
            "spawned": spawned,
            "frames_each": on_screen / spawned if spawned > 0 else 0.0,
        }
        if kind == "tracer":
            widths = [f["tracer_width"] for f in frames if f["tracer"][0] > 0]
            row["median_width_px"] = statistics.median(widths) if widths else 0.0
        out[kind] = row
    return out


def blast_layers(frames):
    """Per blast layer that shows at all: first and last frame, and the frame and size (w, h) of its largest box."""
    out = {}
    for layer in BLAST_LAYERS:
        shown = [(f["frame"], *f["blast"][layer]) for f in frames if f["blast"].get(layer, (0, 0, 0))[0] > 0]
        if shown:
            peak = max(shown, key=lambda s: s[2] * s[3])
            out[layer] = {"first": shown[0][0], "last": shown[-1][0], "peak": peak[0], "size": (peak[2], peak[3])}
    return out


def report(summary, min_px):
    lines = []
    for kind, r in summary.items():
        size = "length" if kind == "tracer" else "across"
        extra = f", width median {r['median_width_px']:.1f} px" if kind == "tracer" else ""
        lines.append(
            f"{kind:7s} in {r['shown'] * 100:5.1f} % of {r['frames']} frames ({r['shown_big'] * 100:5.1f} % at {min_px:g} px or more); "
            f"{size} median {r['median_px']:.1f} px, max {r['max_px']:.1f} px{extra}; {r['spawned']} spawned, "
            f"{r['frames_each']:.2f} frames on screen each"
        )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("film", help="the film's folder (its film.log) or a log file")
    ap.add_argument("--min-px", type=float, default=4.0, help="the size that counts as readable (default 4 px)")
    a = ap.parse_args(argv)
    path = Path(a.film)
    log = path / "film.log" if path.is_dir() else path
    frames = parse(log.read_text(encoding="utf-8", errors="replace").splitlines())
    if not frames:
        print(f"no 'Film read' lines in {log}: film with -Switches -ContentionFxRead", file=sys.stderr)
        return 1
    print(report(summarise(frames, a.min_px), a.min_px))
    for layer, r in blast_layers(frames).items():
        print(f"blast {layer:6s} frames {r['first']}-{r['last']}, largest {r['size'][0]} x {r['size'][1]} px (frame {r['peak']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
