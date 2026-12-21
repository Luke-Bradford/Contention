"""Contact sheets and an mp4 from a film of a fight (#1321): the folder tools/unreal/run_film.ps1 wrote (frame_NNNNN.png and
film.txt, written by the game's film recorder, Source/Contention/Public/ContentionFilm.h).

    python tools/unreal/film_sheets.py <film folder> [--seconds 10] [--no-mp4]

Writes <folder>/sheets/sheet_NN.png: one sheet per 10 s of sim time, 4 x 4 frames picked evenly from that stretch, each labelled
with its sim time and the first listed event (a kill, a building damaged, a fire mission landing ...) of the frames it stands
for, and under the grid every listed event of the stretch with its time. And <folder>/film.mp4 at the film's own frame rate
(real time) if ffmpeg is found: on the PATH, else the file CONTENTION_FFMPEG names, else D:/Contention/tools/ffmpeg/*/bin (the
home server's tools folder, CLAUDE.md "Machines"); without it, no mp4 and a note, not an error.

film.txt (ContentionFilm::FRecorder): lines starting with '#' are the header and the end line; every other line is a frame:
frame <TAB> tick <TAB> m:ss.s <TAB> camera <TAB> events, where events is "-" or parts joined by " | ": first the counted kinds
("shots 14, hits 2"), then each listed event as "<kind>: <detail>", then "+N more".

The parsing and layout are plain Python (tested in test_film_sheets.py, run in CI); the drawing needs Pillow.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

GRID = 4                       # 4 x 4 frames a sheet
TILE_W = 320                   # a tile's width in pixels (a 1280 x 720 frame at a quarter)
LABEL_H = 18                   # the label bar under each tile
HEADER_H = 26
EVENT_LINE_H = 15
MAX_EVENT_LINES = 24           # the event list under the grid stops here ("+N more")
TICKS_PER_SECOND = 20
# The kinds film.txt counts rather than lists, by their names there (ContentionFilm::IsCounted and KindName, in the order
# EventsLine writes them).
COUNTED = ("shots", "hits", "rounds fired", "blasts", "building hits", "wall sections")
FFMPEG_FALLBACK = "D:/Contention/tools/ffmpeg/*/bin/ffmpeg.exe"


class Frame:
    __slots__ = ("index", "tick", "clock", "camera", "events")

    def __init__(self, index, tick, clock, camera, events):
        self.index, self.tick, self.clock, self.camera, self.events = index, tick, clock, camera, events

    def listed(self):
        """The listed events of this frame ("kill: ...", "building damaged: ..."), not the counts or "+N more"."""
        return listed_events(self.events)


def listed_events(events):
    if events in ("", "-"):
        return []
    out = []
    for part in events.split(" | "):
        if re.fullmatch(r"\+\d+ more", part):
            continue
        if ":" not in part and all(re.fullmatch(r"(%s) \d+" % "|".join(COUNTED), c) for c in part.split(", ")):
            continue  # the counts
        out.append(part)
    return out


def more_count(events):
    m = re.search(r"\+(\d+) more$", events or "")
    return int(m.group(1)) if m else 0


def parse_film(text):
    """(header lines, frames) from film.txt's text. A frame line that does not parse raises ValueError naming it."""
    header, frames = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if line.startswith("#"):
            header.append(line[1:].strip())
            continue
        cols = line.split("\t")
        if len(cols) != 5 or not cols[0].isdigit() or not cols[1].isdigit():
            raise ValueError(f"film.txt line {n}: want frame, tick, time, camera, events separated by tabs: {line!r}")
        frames.append(Frame(int(cols[0]), int(cols[1]), cols[2], cols[3], cols[4]))
    return header, frames


def film_fps(header):
    for line in header:
        m = re.search(r"\b(\d+) fps\b", line)
        if m:
            return int(m.group(1))
    return 5


def windows(frames, seconds=10):
    """The frames in stretches of `seconds` of sim time from the first frame's tick: a list of non-empty lists."""
    if not frames:
        return []
    span = seconds * TICKS_PER_SECOND
    start = frames[0].tick
    out = {}
    for f in frames:
        out.setdefault((f.tick - start) // span, []).append(f)
    return [out[k] for k in sorted(out)]


def pick(n, count=GRID * GRID):
    """Indices of `count` frames spread evenly over n (first and last included); all of them when there are fewer."""
    if n <= count:
        return list(range(n))
    return [round(i * (n - 1) / (count - 1)) for i in range(count)]


def tile_label(frames, start, end):
    """A tile's label: the time of frames[start] and the first listed event of frames[start:end] (the frames it stands for)."""
    label = frames[start].clock
    for f in frames[start:end]:
        events = f.listed()
        if events:
            kind = events[0].split(":", 1)[0]
            extra = sum(len(g.listed()) + more_count(g.events) for g in frames[start:end]) - 1
            return f"{label}  {kind}" + (f" +{extra}" if extra > 0 else "")
    return label


def sheet_events(frames):
    """Every listed event of a stretch as "m:ss.s  <event>", in order, with "+N more" lines folded into one count."""
    lines, more = [], 0
    for f in frames:
        for e in f.listed():
            lines.append(f"{f.clock}  {e}")
        more += more_count(f.events)
    if len(lines) > MAX_EVENT_LINES:
        more += len(lines) - MAX_EVENT_LINES
        lines = lines[:MAX_EVENT_LINES]
    if more:
        lines.append(f"+{more} more events (see film.txt)")
    return lines


def sheet_counts(frames):
    """The stretch's counted kinds added up: "shots 120, hits 9"."""
    totals = {}
    for f in frames:
        first = (f.events or "-").split(" | ")[0]
        for c in first.split(", "):
            m = re.fullmatch(r"(%s) (\d+)" % "|".join(COUNTED), c)
            if m:
                totals[m.group(1)] = totals.get(m.group(1), 0) + int(m.group(2))
    return ", ".join(f"{k} {totals[k]}" for k in COUNTED if k in totals)


def _font(size):
    from PIL import ImageFont
    for name in ("consola.ttf", "arial.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_sheet(folder, name, frames, out_path):
    from PIL import Image, ImageDraw
    chosen = pick(len(frames))
    first = Image.open(os.path.join(folder, f"frame_{frames[0].index:05d}.png"))
    tile_h = round(TILE_W * first.height / first.width)
    first.close()
    events = sheet_events(frames)
    width = GRID * TILE_W
    rows = (len(chosen) + GRID - 1) // GRID
    height = HEADER_H + rows * (tile_h + LABEL_H) + 8 + len(events) * EVENT_LINE_H + 8
    sheet = Image.new("RGB", (width, height), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    big, small = _font(16), _font(12)
    counts = sheet_counts(frames)
    draw.text((8, 4), f"{name}   {frames[0].clock} - {frames[-1].clock}   ticks {frames[0].tick}-{frames[-1].tick}"
              + (f"   {counts}" if counts else ""), fill=(235, 235, 235), font=big)
    for k, i in enumerate(chosen):
        x, y = (k % GRID) * TILE_W, HEADER_H + (k // GRID) * (tile_h + LABEL_H)
        path = os.path.join(folder, f"frame_{frames[i].index:05d}.png")
        if os.path.exists(path):
            with Image.open(path) as im:
                sheet.paste(im.convert("RGB").resize((TILE_W, tile_h)), (x, y))
        else:
            draw.rectangle((x, y, x + TILE_W - 1, y + tile_h - 1), outline=(200, 60, 60))
            draw.text((x + 6, y + 6), "frame missing", fill=(200, 60, 60), font=small)
        end = chosen[k + 1] if k + 1 < len(chosen) else len(frames)
        draw.text((x + 4, y + tile_h + 2), tile_label(frames, i, end), fill=(250, 210, 120), font=small)
    y = HEADER_H + rows * (tile_h + LABEL_H) + 8
    for line in events:
        draw.text((8, y), line[:200], fill=(210, 210, 210), font=small)
        y += EVENT_LINE_H
    sheet.save(out_path)


def find_ffmpeg():
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    named = os.environ.get("CONTENTION_FFMPEG", "")
    if named and os.path.isfile(named):
        return named
    found = sorted(glob.glob(FFMPEG_FALLBACK))
    return found[-1] if found else None


def mp4_command(ffmpeg, folder, fps, out_path):
    return [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(folder, "frame_%05d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", out_path]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--seconds", type=int, default=10, help="sim seconds a sheet covers (default 10)")
    ap.add_argument("--no-mp4", action="store_true")
    ap.add_argument("--name", default=None, help="the film's name on each sheet (default: the folder's name)")
    args = ap.parse_args(argv)
    film_txt = os.path.join(args.folder, "film.txt")
    try:
        with open(film_txt, encoding="utf-8") as f:
            header, frames = parse_film(f.read())
    except (OSError, ValueError) as e:
        print(f"film sheets: {e}", file=sys.stderr)
        return 1
    if not frames:
        print(f"film sheets: {film_txt} has no frames", file=sys.stderr)
        return 1
    name = args.name or os.path.basename(os.path.normpath(args.folder))
    sheets = os.path.join(args.folder, "sheets")
    os.makedirs(sheets, exist_ok=True)
    for old in glob.glob(os.path.join(sheets, "sheet_*.png")):
        os.remove(old)
    stretches = windows(frames, args.seconds)
    for n, stretch in enumerate(stretches, 1):
        draw_sheet(args.folder, name, stretch, os.path.join(sheets, f"sheet_{n:02d}.png"))
    print(f"film sheets: {len(frames)} frames, {len(stretches)} sheets of {args.seconds} s in {sheets}")
    if args.no_mp4:
        return 0
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print("film sheets: no ffmpeg (PATH, CONTENTION_FFMPEG, D:/Contention/tools/ffmpeg): no mp4")
        return 0
    out = os.path.join(args.folder, "film.mp4")
    result = subprocess.run(mp4_command(ffmpeg, args.folder, film_fps(header), out), capture_output=True, text=True)
    if result.returncode != 0:
        print(f"film sheets: ffmpeg failed: {result.stderr.strip()}", file=sys.stderr)
        return 1
    print(f"film sheets: {out} ({film_fps(header)} fps, real time)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
