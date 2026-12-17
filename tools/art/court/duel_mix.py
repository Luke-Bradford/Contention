"""Audit a private Battle burst against the original offline stereo mix.

Read Unreal's per-frame log clock (which wraps after 999) rather than the
host clock. Keep the actual submix, including any scheduling or voice gaps.
No added cues, peak normalisation, resampling or retiming.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess

import numpy as np

FPS = 30
RATE = 48000
STEP = RATE // FPS
# The non-realtime device renders whole callbacks. A difference of one video
# frame or more means we cannot associate a sound with a particular frame.
CLOCK = r"^\[[^]\r\n]+\]\[\s*(\d{1,3})\][^\r\n]*?"


def single(log, pattern):
    found = re.findall(CLOCK + pattern, log, re.MULTILINE)
    if len(found) != 1:
        raise ValueError(f"Need one match for {pattern}, got {len(found)}")
    return found[0]


def plan(log, tag):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", tag):
        raise ValueError("Expected one simple capture name")
    begin, first, n = map(int, single(log, r"CourtMix begin frame=(\d+) count=(\d+)"))
    end, last, channels, rate, floats = map(
        int, single(log, r"CourtMix end frame=(\d+) channels=(\d+) rate=(\d+) samples=(\d+)")
    )
    if not 30 <= n <= 900 or last - first != n - 1 or (end - begin) % 1000 != n - 1:
        raise ValueError("Inconsistent engine and mix clocks")
    if channels != 2 or rate != RATE or floats % 2 or abs(floats // 2 - n * STEP) >= STEP:
        raise ValueError(f"Unsupported mixer or clock drift: {floats} samples at {rate} Hz in {n} frames")
    mix, count = map(int, single(log, rf"-ContentionAt [\d.]+ s: Court\.Mix (\d+) {tag}$"))
    if mix != begin or count != n:
        raise ValueError("Wrong mix name or start")
    start, length = map(int, single(log, rf"-ContentionAt [\d.]+ s: Contention\.CaptureBurst (\d+) {tag}$"))
    shots = re.findall(CLOCK + r'Tracing Screenshot "frame_(\d+)" taken with size: 1920 x 1080', log, re.MULTILINE)
    if not 1 <= length <= 600 or len(shots) != length:
        raise ValueError("Incomplete burst")
    for i, (clock, number) in enumerate(shots):
        if int(number) != i or (int(clock) - start) % 1000 != i:
            raise ValueError(f"Gap or duplicate at frame {i}")
    skip = (start - begin) % 1000
    if skip < 1 or skip + length >= n:
        raise ValueError("Audio must include pre-roll and tail")
    return dict(tag=tag, frames=length, skip=skip, floats=floats, error_samples=floats // 2 - n * STEP)


def measure(samples, timing):
    if samples.size != timing["floats"] or not np.isfinite(samples).all():
        raise ValueError("Truncated or invalid PCM")
    first = timing["skip"] * STEP
    window = samples.reshape(-1, 2)[first : first + timing["frames"] * STEP]
    levels = np.max(np.abs(window.reshape(timing["frames"], STEP, 2)), axis=(1, 2))
    if max(levels) < 1e-4:
        raise ValueError("Silent burst")
    return dict(
        peak=float(max(levels)),
        clipped=int(np.count_nonzero(np.abs(window) >= 1)),
        peak_frame=int(np.argmax(levels)),
        peak_by_frame=[round(float(x), 6) for x in levels],
    )


def audit(folder, log):
    timing = plan(log.read_text(encoding="utf-8", errors="replace"), folder.name)
    expected = {f"frame_{i:02d}.png" for i in range(timing["frames"])}
    if expected != {p.name for p in folder.glob("frame_*.png")}:
        raise ValueError("Frame set differs from log")
    samples = np.fromfile(folder / "master.f32", dtype="<f4")
    return timing | measure(samples, timing)


def encode(ffmpeg, folder, timing, output):
    first = timing["skip"] * STEP
    stop = first + timing["frames"] * STEP
    subprocess.run(
        [
            str(ffmpeg), "-hide_banner", "-loglevel", "error", "-n",
            "-framerate", str(FPS), "-start_number", "0", "-i", str(folder / "frame_%02d.png"),
            "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(folder / "master.f32"),
            "-af", f"atrim=start_sample={first}:end_sample={stop},asetpts=PTS-STARTPTS",
            "-c:a", "aac", "-b:a", "192k", "-c:v", "libx264", "-threads", "3", "-preset", "slow",
            "-crf", "20", "-g", "90", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
        ],
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("--mp4", type=Path)
    parser.add_argument("--ffmpeg", type=Path, default=Path("ffmpeg"))
    args = parser.parse_args()
    evidence = audit(args.folder, args.log)
    if args.mp4:
        encode(args.ffmpeg, args.folder, evidence, args.mp4)
    print(json.dumps(evidence))
