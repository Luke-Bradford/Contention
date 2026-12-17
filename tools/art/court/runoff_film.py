"""Compress the stages of a cosmetic burnout into two matched ten-second takes."""

from pathlib import Path
import subprocess
import sys
import wave

import numpy as np

from deck_fire import WIDTH, HEIGHT, HEIGHTS
from deck_film import sound, RATE
from runoff_stage import VARIANTS, COUNT, SECONDS, FPS, Apron, levels


def mix(height, variant, pulses, arcs):
    if variant not in VARIANTS or height not in HEIGHTS or np.shape(pulses) != (64,):
        raise ValueError("Unknown audio cue")
    t = np.arange(COUNT) / FPS
    wet = variant == "spill"
    heat, floor, _, grey = levels(t, wet)
    envelope = np.tile(pulses, COUNT // 64) * heat
    if wet:
        envelope += 0.12 * floor
    envelope += 0.18 * grey
    raw = sound(height, envelope, loops=2).astype("f") / 32768
    if wet:
        rng = np.random.default_rng(5619)
        # A small hiss at each landing, close camera only for the high end.
        for born, _, _, life in arcs[::4]:
            landing = born + life
            if not 0 <= landing < SECONDS:
                raise ValueError("Landing outside clip")
            i = round(landing * RATE)
            if i >= len(raw):
                raise ValueError("Landing outside clip")
            dt = np.arange(round(0.139 * RATE)) / RATE
            tap = rng.normal(size=len(dt))
            tap = np.convolve(tap, np.ones(4 if height == 40 else 14) / 4, mode="same")
            tap *= np.exp(-dt * 44) * (0.051 if height == 40 else 0.007)
            n = min(len(tap), len(raw) - i)
            raw[i : i + n] += tap[:n, None] * np.array([1.06, 0.97])
    return np.rint(np.clip(raw, -0.99, 0.99) * 32767).astype("<i2")


def encode(root, h, variant, ff, scene=Apron):
    if h not in HEIGHTS or variant not in VARIANTS:
        raise ValueError("Unknown take")
    c = scene(root, h)
    label = f"{variant}{h}"
    dest = root / "light"
    dest.mkdir(exist_ok=True)
    movie = dest / (label + ".mp4")
    audio = root / (label + ".wav")
    if movie.exists() or audio.exists():
        raise FileExistsError(label)
    with wave.open(str(audio), "wb") as track:
        track.setparams((2, 2, RATE, SECONDS * RATE, "NONE", ""))
        track.writeframes(mix(h, variant, c.energy, c.arcs).tobytes())
    args = [
        ff,
        "-nostdin",
        "-n",
        "-v",
        "error",
        "-xerror",
        "-f",
        "rawvideo",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-pix_fmt",
        "rgb24",
        "-framerate",
        f"{COUNT}/{SECONDS}",
        "-i",
        "pipe:0",
        "-i",
        audio,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "4",
        "-crf",
        "16",
        "-g",
        str(COUNT // 2),
        "-c:a",
        "aac",
        "-b:a",
        "144k",
        "-movflags",
        "+faststart",
        movie,
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as run:
        with run.stdin:
            for i in range(COUNT):
                run.stdin.write(c.draw(i, variant).tobytes())
                if i % 64 == 0:
                    print(label, i, flush=True)
        if run.wait():
            raise RuntimeError("Encode failed")
    print(label, movie.stat().st_size, flush=True)


if __name__ == "__main__":
    root, h, take, ff = sys.argv[1:]
    encode(Path(root).resolve(strict=True), int(h), take, ff)
