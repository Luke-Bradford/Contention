"""Verify both films at both heights, the soundtrack and the four held frames."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import wave

import numpy as np

from aftermath_review import deliver
from junction_clock import HERE, VIEWS, FPS
from junction_review import decode_movie, screen
from shear_review import stage_still
from volley_atlas import load
from volley_movie import BEAT, COUNT, RATE

CUTS = ("earlier", "revised")
FILES = {f"{cut}{h}.{ext}" for h in VIEWS for cut in CUTS for ext in ("mp4", "webp")}


def page(pins):
    if set(pins) != FILES or any(
        not re.fullmatch("[0-9a-f]{64}", v) for v in pins.values()
    ):
        raise ValueError("Incomplete study")
    parent = (HERE / "aftermath.html").read_text(encoding="utf8")
    template = (HERE / "volley.html").read_text(encoding="utf8")
    style = parent.split("<style>")[1].split("</style>")[0].strip()
    return (
        template.replace("__STYLE__", style)
        .replace("__MEDIA__", json.dumps(pins, sort_keys=True, separators=(",", ":")))
        .encode("utf8")
    )


def preview(ff, path, write):
    dest = path.with_suffix(".webp")
    frame = [
        ff,
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-i",
        path,
        "-vf",
        f"select=eq(n\\,{BEAT + 1})",
        "-frames:v",
        "1",
        "-threads",
        "1",
    ]
    data = subprocess.check_output(
        [*frame, "-c:v", "libwebp", "-quality", "89", "-f", "webp", "pipe:1"],
        timeout=90,
    )
    if write:
        stage_still(dest, data)
    if dest.read_bytes() != data or len(data) > 400000:
        raise ValueError("Wrong cover")
    rgb = subprocess.check_output(
        [*frame, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], timeout=90
    )
    return np.frombuffer(rgb, "u1").reshape(720, 1280, 3)


def highlights(earlier, revised):
    if sum(revised) and sum(revised) >= sum(earlier):
        raise ValueError("Clipped highlights")


def inspect(h, root, ff, write):
    with wave.open(str(root / f"{h}.wav"), "rb") as src:
        if src.getparams()[:4] != (2, 2, RATE, COUNT * RATE // FPS):
            raise ValueError("Guide clock")
        pcm = np.frombuffer(src.readframes(src.getnframes()), "<i2").reshape(-1, 2)
    levels = np.mean(abs(pcm.astype("f").reshape(COUNT, -1)), axis=1)
    peak = int(levels.argmax())
    if not BEAT <= peak <= BEAT + 3 or levels[peak] < 2 * np.mean(levels[:BEAT]):
        raise ValueError("Audio cue")
    casts = json.loads((root / f"view{h}" / "0.json").read_bytes())["casts"]
    if len(casts) != 4:
        raise ValueError("Source count")
    counts = []
    takes = []
    for cut in CUTS:
        path = root / "light" / f"{cut}{h}.mp4"
        if path.stat().st_size > 3000000:
            raise ValueError("Playback size")
        gray, corr = decode_movie(path, ff, pcm, COUNT)
        takes.append(gray)
        shot = preview(ff, path, write)
        clipped = []
        for item in casts:
            pt = np.array(item["start"]) + np.array(item["axis"]) * 1.55
            x, y = screen(pt, h)
            r = 12 if h == 40 else 4
            if not (r <= x < 320 - r and r <= y < 180 - r):
                raise ValueError("Outside view")
            sample = gray[:, y - r : y + r, x - r : x + r]
            light = np.max(sample[BEAT : BEAT + 3] - sample[BEAT - 2])
            drift = np.mean(abs(sample[BEAT + 10] - sample[BEAT - 2]))
            if light < 60 or drift < 1.5:
                raise ValueError(f"Missing flash or smoke at {x},{y}")
            rgb = shot[4 * (y - r) : 4 * (y + r), 4 * (x - r) : 4 * (x + r)]
            clipped.append(int(np.all(rgb >= 240, axis=2).sum()))
        counts.append(clipped)
        print(path.name, "bright", clipped, "sound", peak, np.round(corr, 4))
    diff = np.abs(takes[0] - takes[1])
    if (
        diff[:BEAT].mean() > 1
        or diff[BEAT + 7 :].mean() > 1
        or diff[BEAT + 1].max() < 55
    ):
        raise ValueError("Mismatched control")
    highlights(*counts)


def release(root, ff, publish):
    load(root / "Release")
    for h in VIEWS:
        inspect(h, root, ff, not publish)
    pins = {
        name: sha256((root / "light" / name).read_bytes()).hexdigest()
        for name in sorted(FILES)
    }
    deliver(root, publish, pins, page(pins), "Volley", FILES)


if __name__ == "__main__":
    mode, path, fire, ff = sys.argv[1:]
    if mode not in ("verify", "publish"):
        raise ValueError("Review action")
    sys.path.append(str(Path(fire).resolve(strict=True)))
    release(
        Path(path).resolve(strict=True),
        Path(ff).resolve(strict=True),
        mode == "publish",
    )
