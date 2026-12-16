"""Encode matched five-second looks and check the decoded comparison."""

from pathlib import Path
import wave
import subprocess
import sys
import numpy as np

from deck_check import verify
from deck_draw import COUNT, SECONDS, VIEWS, LOOKS, Court, shade
from deck_fire import HEIGHT, WIDTH, HEIGHTS

RATE = 48000
LENGTH = SECONDS * RATE
FILES = {f"{view}_{take}.mp4" for view in VIEWS for take in LOOKS}


def sound(height, energy, loops=1):
    if (
        height not in HEIGHTS
        or loops not in (1, 2)
        or np.shape(energy) != (COUNT * loops,)
        or not np.isfinite(energy).all()
    ):
        raise ValueError("Audio inputs")
    # All original synthesis. Dry crackle over low, gusting filtered noise.
    rng = np.random.default_rng(19916)
    length = LENGTH * loops
    seconds = SECONDS * loops
    x = np.arange(length) / RATE
    hz = np.fft.rfftfreq(length, 1 / RATE)

    def band(lo, hi):
        spectrum = np.fft.rfft(rng.normal(size=length))
        gain = 1 / np.sqrt((1 + (hz / hi) ** 4) * (1 + (lo / np.maximum(hz, 1)) ** 4))
        data = np.fft.irfft(spectrum * gain)
        return data / data.std()

    gust = band(0.45, 3)
    swell = np.interp(x, np.arange(COUNT * loops) * SECONDS / COUNT, energy)
    base = (
        (0.037 * band(51, 161) + 0.015 * band(230, 680) + 0.006 * band(1100, 6100))
        * np.clip(1 + 0.14 * gust, 0.6, 1.4)
        * swell**1.8
    )
    stereo = np.stack([base + 0.01 * band(140, 1400) for _ in range(2)], axis=-1)
    for i in range(184 * loops):
        start = int(rng.uniform(0.009, seconds - 0.09) * RATE)
        t = x[:3100]
        pulse = np.exp(-t * rng.uniform(75, 380)) * rng.normal(size=len(t))
        click = pulse * (0.008 + 0.111 * rng.random() ** 5) * swell[start]
        bias = rng.uniform(-0.33, 0.33)
        stereo[start : start + len(t)] += click[:, None] * np.array(
            [1 - bias, 1 + bias]
        )
    if height == 150:
        stereo = (
            np.fft.irfft(
                np.fft.rfft(stereo, axis=0) / (1 + (hz / 1400) ** 2)[:, None], axis=0
            )
            * 0.42
        )
    stereo *= np.clip(np.minimum(x, seconds - x) / 0.021, 0, 1)[:, None]
    return np.rint(np.tanh(1.51 * stereo) * 32767).astype("<i2")


def encode(root, view, take, ff):
    label = f"{view}_{take}"
    if label + ".mp4" not in FILES:
        raise ValueError(label)
    dest = root / "light"
    dest.mkdir(exist_ok=True)
    movie = dest / (label + ".mp4")
    if movie.exists():
        raise FileExistsError(movie)
    verify(root / "Kit")
    camera = Court(root, view)
    maps = shade(take, camera, root)
    a = maps[0][..., 3].mean(axis=(1, 2))
    energy = np.tile((a + 0.53 * np.roll(a, 32)) / (1.53 * a.mean()), 2)
    audio = root / (label + ".wav")
    with wave.open(str(audio), "wb") as track:
        track.setparams((2, 2, RATE, LENGTH, "NONE", ""))
        track.writeframes(sound(camera.h, energy).tobytes())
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
        "17",
        "-g",
        str(COUNT),
        "-c:a",
        "aac",
        "-b:a",
        "152k",
        "-movflags",
        "+faststart",
        movie,
    ]
    occlusion = []
    with subprocess.Popen(args, stdin=subprocess.PIPE) as run:
        with run.stdin:
            for i in range(COUNT):
                pixels, loss, power = camera.render(i, take, maps)
                if abs(power - energy[i]) > 1e-5:
                    raise ValueError("Detached audio envelope")
                occlusion.append(loss)
                run.stdin.write(pixels.tobytes())
                if i % 32 == 0:
                    print(label, i, flush=True)
        if run.wait():
            raise RuntimeError("Encode failed")
    low, high = np.min(occlusion), np.max(occlusion)
    if not (0 <= low <= high < 0.45 and (low > 0.01 if take == "new" else high < 0.01)):
        raise ValueError((label, low, high))
    print(
        label, "masked fraction", low, high, "bytes", movie.stat().st_size, flush=True
    )


if __name__ == "__main__":
    root, view, ff = sys.argv[1:]
    for take in LOOKS:
        encode(Path(root).resolve(), view, take, ff)
