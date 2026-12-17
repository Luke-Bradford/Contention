"""Stereo guide to the two breaks. Sourced from the private #802 library."""

import json
import wave
import numpy as np

from house_audio import add, read, mix
from house_clock import HERE
from street_audio import TRACKS, RATE
from street_timing import BEATS
from slate_clock import CUES, LEAD, ROOM, COUNT, FPS


def landings(bus, batches):
    # Time each short, damped rattle to the mesh bake's first ground contact.
    rng = np.random.default_rng(916)
    for frame, batch in zip(CUES[1:], batches, strict=True):
        for delay in batch["land_s"]:
            t = np.arange(RATE // 5) / RATE
            note = rng.uniform(410, 1250)
            click = rng.normal(size=len(t)) * np.exp(-t * 316)
            ring = sum(
                amp * np.sin(2 * np.pi * note * ratio * t)
                for ratio, amp in [(1, 1), (1.63, 0.58), (2.75, 0.31)]
            )
            click += ring * np.exp(-t * rng.uniform(36, 79))
            pan = rng.uniform(-0.39, 0.1)
            add(bus, click, frame / FPS + delay, rng.uniform(570, 1260), pan)


def guide(root, far):
    # The street study also had two earlier events. Omit those tails.
    bank = read(root)
    bus = np.zeros((COUNT * RATE // FPS, 2))
    for key, beat, offset, gain, pan in TRACKS:
        if beat in (None, "facade", "fall"):
            t = (BEATS.get(beat, LEAD) - LEAD) / FPS + offset
            add(bus, bank[key], t, gain, pan)
    bus *= 23500 / np.max(np.abs(bus))
    start = ROOM * RATE // FPS
    room = mix(bank, False)[: len(bus) - start]
    fade = np.minimum(1, np.arange(len(room)) / (0.44 * RATE))[:, None]
    bus[start:] += (room - bus[start:]) * fade
    batches = json.loads((HERE / "slate_motion.json").read_bytes())["batches"]
    landings(bus, batches)
    if far:
        kernel = np.hanning(25)
        for ch in bus.T:
            ch[:] = np.convolve(ch, kernel / kernel.sum(), mode="same") * 0.59
    bus[:1200] *= np.linspace(0, 1, 1200)[:, None]
    bus[-9600:] *= np.linspace(1, 0, 9600)[:, None]
    if not np.isfinite(bus).all() or np.abs(bus).max() >= 32000:
        raise ValueError("Invalid guide level")
    for frame in CUES:
        i = frame * RATE // FPS
        if np.abs(bus[i : i + RATE // 4]).max() < 1100:
            raise ValueError(f"Missing break at {frame}")
    return np.rint(bus).astype("<i2")


def save(root, dest, far):
    pcm = guide(root, far)
    with wave.open(str(dest), "wb") as out:
        out.setparams((2, 2, RATE, len(pcm), "NONE", "NONE"))
        out.writeframes(pcm.tobytes())
