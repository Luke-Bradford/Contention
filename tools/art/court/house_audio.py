"""Private stereo listening comparison. #802 cuts plus procedural glass, timber and fire."""

import json
import wave

import numpy as np

from house_clock import HERE, HIT, COUNT, FPS, FLAME, flicker, RISE, PIECES
from street_audio import RATE, read_track
from street_verify import sha

LENGTH = COUNT * RATE // FPS
CONTACT = HIT / FPS
TRACKS = (
    ("amb_village/loop_a", 0, 0.069, -0.13),
    ("incoming_heavy/rush_1", CONTACT - 1.97, 0.24, -0.07),
    ("blast_medium/close/single/medium_0", CONTACT - 0.03, 0.98, -0.105),
    ("impact_plaster/plaster_1", CONTACT - 0.009, 0.68, -0.16),
    ("blast_debris/debris_1", CONTACT + 0.055, 0.41, 0.04),
    ("blast_debris/debris_0", CONTACT + 0.87, 0.58, -0.179),
)


def read(root):
    pins = json.loads((HERE / "street_audio.json").read_bytes())
    bank = {}
    for key, *_ in TRACKS:
        wav = root / (key + ".wav")
        if sha(wav) != pins[key]:
            raise ValueError("Wrong audio " + key)
        bank[key] = read_track(wav)
    return bank


def add(bus, sound, when, gain, pan):
    index = round(when * RATE)
    start = max(0, index)
    end = min(start + len(sound) - max(0, -index), len(bus))
    if end <= start:
        return
    cut = sound[start - index : end - index]
    bus[start:end] += cut[:, None] * gain * np.sqrt([1 - pan, 1 + pan])


def breakage(bus, rng, times):
    # Ringing at fracture, then the first touch of each piece on the ground.
    for kind, delay in zip(PIECES, times, strict=True):
        glass = kind == "glass"
        base = rng.uniform(1810, 4350) if glass else rng.uniform(103, 410)
        peak = 0.125 if kind == "sash" else (0.032 if glass else 0.029)
        t = np.arange(int(0.19 * RATE)) / RATE
        decay = np.exp(-t * (24 if glass else 47))
        click = rng.normal(size=len(t)) * np.exp(-t * 625) * 0.58
        for ratio, amount in [(1, 1), (1.49, 0.53), (2.16, 0.21)]:
            click += amount * decay * np.sin(2 * np.pi * base * ratio * t)
        pan = rng.uniform(-0.41, 0.15)
        if glass:
            add(bus, click, CONTACT + rng.uniform(0.003, 0.08), 0.069, pan)
        add(bus, click, CONTACT + delay, peak, pan)
        add(bus, click, CONTACT + delay + rng.uniform(0.19, 0.42), peak * 0.24, pan)


def fire(bus, rng):
    t = np.arange(LENGTH) / RATE
    frame = t * FPS
    pulse = np.interp(frame, np.arange(COUNT), [flicker(f, 3) for f in range(COUNT)])
    build = np.clip((frame - FLAME) / (RISE + 22 - FLAME), 0, 1)
    for side in (-0.51, 0.51):
        hiss = rng.normal(size=LENGTH)
        # Low rolling noise in the room, irregular bursts of brighter detail.
        rumble = np.convolve(hiss, np.hanning(331), mode="same")
        rumble -= np.convolve(rumble, np.ones(1056) / 1056, mode="same")
        rush = np.convolve(hiss, np.hanning(37), mode="same")
        sound = (
            (rumble * 0.00285 + rush * 0.0026 + hiss * 0.0017)
            * build
            * (0.69 + 0.31 * pulse)
        )
        add(bus, sound, 0, 1, side)
    for _ in range(168):
        when = rng.uniform(FLAME / FPS, COUNT / FPS)
        x = np.arange(3800) / RATE
        sharp = rng.uniform(71, 517)
        pop = (
            rng.normal(size=len(x)) * 0.28
            + np.sin(2 * np.pi * rng.uniform(260, 1570) * x) * 0.77
        )
        amp = rng.uniform(0.008, 0.082) * min(1, (when - FLAME / FPS) * 0.91)
        add(bus, pop * np.exp(-sharp * x), when, amp, rng.uniform(-0.74, 0.48))


def mix(bank, far):
    bus = np.zeros((LENGTH, 2))
    for key, when, gain, pan in TRACKS:
        clip = bank[key]
        if key == "amb_village/loop_a":
            clip = clip[8 * RATE :]
        add(bus, clip, when, gain, pan)
    rng = np.random.default_rng(714)
    times = json.loads((HERE / "house_motion.json").read_bytes())["landing_s"]
    breakage(bus, rng, times)
    fire(bus, rng)
    # Short shared reflections keep the foreground transients distinct.
    dry = bus.copy()
    for ms, gain in [(29, 0.128), (53, 0.095), (108, 0.042)]:
        lag = round(ms * RATE / 1000)
        bus[lag:] += dry[:-lag, ::-1] * gain
    bus[:1200] *= np.linspace(0, 1, 1200)[:, None]
    bus[-7200:] *= np.linspace(1, 0, 7200)[:, None]
    bus *= 26100 / np.max(np.abs(bus))
    if far:
        kernel = np.hanning(25)
        for ch in bus.T:
            ch[:] = np.convolve(ch, kernel / kernel.sum(), mode="same") * 0.59
    pcm = np.rint(bus).astype("<i2")
    peak = np.abs(pcm[HIT * RATE // FPS : (HIT + 3) * RATE // FPS]).max()
    if peak < 3800 or pcm[5 * RATE : 7 * RATE].std() < 105:
        raise ValueError("Missing cue or fire bed")
    return pcm


def save(path, pcm):
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, LENGTH, "NONE", "NONE"))
        out.writeframes(pcm.tobytes())
