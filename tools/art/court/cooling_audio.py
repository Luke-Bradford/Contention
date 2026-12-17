"""Continue the existing street mix with local fire and the same village beds."""

import sys
import wave
from pathlib import Path

import numpy as np

from aftermath_compose import guide
from cooling_clock import END, ease
from junction_audio import RATE, engine_loop
from junction_clock import FPS, VIEWS
from junction_review import audio


def fire(n):
    if n <= 8 * RATE + 1100:
        raise ValueError("Guide too short for a complete crackle")
    rng = np.random.default_rng(180916)
    t = np.arange(n) / RATE
    frame = t * FPS
    noise = rng.standard_normal(n)
    low = np.convolve(noise, np.ones(140) / 140, mode="same")
    high = np.convolve(noise, np.ones(10) / 10, mode="same")
    flutter = np.interp(t, np.linspace(0, t[-1], 187), rng.uniform(0.43, 0.98, 187))
    signal = flutter * (0.77 * low + 0.074 * high)
    for start in rng.integers(8 * RATE, n - 1100, 201):
        a = np.arange(1100)
        crack = rng.standard_normal(1100) * np.exp(-a / rng.uniform(42, 166))
        signal[start : start + 1100] += crack * rng.uniform(0.014, 0.131)
    pulse = ease(frame, 192, 287) * (1 - ease(frame, 334, 428))
    return pulse * signal


def mix(root, work, h):
    from exchange_audio import stereo, BEDS, read_bank
    from armour_audio import RETURNS

    if h not in VIEWS:
        raise ValueError("Camera")
    base = root.parent / "Aftermath"
    guide(base, h)
    prior = audio(base / f"{h}.wav")
    bank = read_bank(work)
    index = np.arange(END * RATE // FPS)
    frame = index * FPS / RATE
    width = 1 if h == 40 else 0.31
    sound = stereo(engine_loop(bank[BEDS["stationary"]], index) * 0.116, width * 0.45)
    sound += stereo(engine_loop(bank[BEDS["air"]], index) * 0.13, 0)
    sound += stereo(fire(len(index)), -0.36 * width)
    dry = sound.copy()
    for delay, weight in RETURNS:
        sound[delay:] += dry[:-delay, ::-1] * weight
    if h == 150:
        for c in range(2):
            sound[:, c] = np.convolve(sound[:, c], np.ones(6) / 6, mode="same")
        sound *= 0.68
    pcm = np.tanh(1.44 * sound) * 25000
    join = ease(frame[: len(prior)], 232, 258)[:, None]
    pcm[: len(prior)] = prior + join * (pcm[: len(prior)] - prior)
    pcm *= (1 - ease(frame, END - 15, END - 1))[:, None]
    return np.rint(pcm).astype("<i2")


def read(path):
    with wave.open(str(path), "rb") as f:
        if f.getparams()[:4] != (2, 2, RATE, END * RATE // FPS):
            raise ValueError("Truncated audio guide")
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2)


if __name__ == "__main__":
    root, vehicles, work = map(lambda v: Path(v).resolve(strict=True), sys.argv[1:])
    sys.path.append(str(vehicles))
    for h in VIEWS:
        track = mix(root, work, h)
        path = root / f"{h}.wav"
        with wave.open(str(path), "wb") as file:
            file.setparams((2, 2, RATE, len(track), "NONE", "NONE"))
            file.writeframes(track.tobytes())
        if not np.array_equal(track, read(path)):
            raise RuntimeError("Audio write")
        print(h, np.std(track.reshape(21, RATE, 2), axis=(1, 2)).round())
