"""Measure timing and A/B continuity on decoded pictures and sound for the locked views."""

from pathlib import Path
import subprocess
import sys

import numpy as np

from exchange_audio import RATE, SAMPLES, mix, read_bank
from exchange_review import COUNT, DIVERGE, SIZES, TAKES, check_inputs, inspect

# Screen-space windows in the 1280 by 720 deliveries. No simulation coordinates.
VIEWS = {
    40: (
        (300, 240, 1080, 490),
        (940, 320, 1060, 430),
        (646, 310, 910, 435),
        (436, 283, 624, 393),
        (501, 399, 617, 459),
    ),
    150: (
        (490, 278, 802, 442),
        (723, 345, 776, 395),
        (647, 341, 716, 404),
        (579, 333, 637, 372),
        (596, 376, 638, 407),
    ),
}


def decode(ffmpeg, path, args):
    return subprocess.check_output(
        [ffmpeg, "-nostdin", "-loglevel", "error", "-xerror", "-i", path, *args, "-"]
    )


def measure(ffmpeg, path, cues, height, expected):
    inspect(path, ffmpeg)
    pcm = np.frombuffer(
        decode(ffmpeg, path, ["-vn", "-ac", "2", "-ar", str(RATE), "-f", "f32le"]),
        "<f4",
    ).reshape(-1, 2)[:SAMPLES]
    if pcm.shape != expected.shape or not np.max(abs(pcm)) < 1.0:
        raise ValueError(f"Clipped or short mix {path}")
    corr = np.min(
        [np.corrcoef(x, y)[0, 1] for x, y in zip(pcm.T, expected.T, strict=True)]
    )
    if not corr > 0.96:
        raise ValueError(f"Mix or synchronization changed {path}")
    # Decode Y directly and retain only the street between comparisons.
    box, source, travel, truck, road = VIEWS[height]
    x, y, end, bottom = box
    filt = f"crop={end - x}:{bottom - y}:{x}:{y},extractplanes=y"
    raw = decode(
        ffmpeg, path, ["-an", "-vf", filt, "-pix_fmt", "gray", "-f", "rawvideo"]
    )
    frames = np.frombuffer(raw, np.uint8).reshape(COUNT, bottom - y, end - x)

    def peak(i, view):
        a, b, c, d = view
        return int(frames[i, b - y : d - y, a - x : c - x].max())

    peaks = []
    for cue in cues["cues"]:
        start = cue["departure"]
        stop = cue["contact"]
        target = truck if cue["visible_on"] == "truck" else road
        levels = [
            peak(start, source),
            *(peak(i, travel) for i in range(start + 1, stop)),
            peak(stop, target),
        ]
        if (
            min(levels) < 170
            or levels[0] <= peak(start - 1, source) + 25
            or levels[-1] <= peak(stop - 1, target) + 25
        ):
            raise ValueError(f"Missing cue {path} at {start} with {levels}")
        peaks.append(levels)
    print(
        path.name,
        "peak",
        round(float(abs(pcm).max()), 3),
        "mix correlation",
        round(float(corr), 4),
        "picture peaks",
        peaks,
    )
    return frames


def compare(ffmpeg, folder, bank, cues, heights=SIZES):
    for height in heights:
        a, b = (
            measure(
                ffmpeg,
                folder / f"{take}{height}.mp4",
                cues[take],
                height,
                mix(cues[take], bank, height),
            )
            for take in TAKES
        )
        # Independent H.264 rate control can change luma slightly even on a shared plate.
        diff = abs(a.astype(np.int16) - b)
        opening = diff[:DIVERGE].mean(axis=(1, 2)).max()
        final = np.count_nonzero(diff[-1] > 30)
        print(
            height,
            "max mean opening difference",
            round(float(opening), 3),
            "changed final pixels",
            final,
        )
        if opening > 2 or final < 400:
            raise ValueError("Unmatched opening or indistinguishable ending")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    compare(
        sys.argv[3], root / "review", read_bank(Path(sys.argv[2])), check_inputs(root)
    )
