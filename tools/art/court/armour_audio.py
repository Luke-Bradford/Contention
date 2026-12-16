"""Seven-second stereo mix for the private grounded bodywork film."""

import json
import wave

import numpy as np

from armour_motion import COUNT, FPS, HITS, LEAD, STOP, travel, HERE, digest
from exchange_audio import load, read_bank, stereo, RATE, BEDS, CUTS

FRAMES = COUNT * RATE // FPS
VIEWS = ("40", "150", "detail")
GLANCES = ("hit_bounce/bounce_a_0", "hit_bounce/bounce_b_0", "hit_bounce/bounce_b_1")
MOTOR = "engine_tracked_heavy/loop_a"
WEIGHT = "blast_medium/mid/single/medium_0"
DEBRIS = "blast_debris/debris_1"
EXTRA = (*GLANCES, MOTOR, WEIGHT, DEBRIS)
PANELS = {"rear": "arch", "middle": "door", "forward": "mirror", "lid": "breaks"}


def bank(work):
    cuts = read_bank(work)
    pins = json.loads((HERE / "armour_audio.json").read_bytes())
    for name in EXTRA:
        path = work / "802/wav" / (name + ".wav")
        if digest(path) != pins[name]:
            raise ValueError("Changed track " + name)
        cuts[name] = load(path)
    return cuts


def score(data):
    # Each tuple gives a clip, frame, level and horizontal screen position in the 40 m view.
    def existing(name, idx=0):
        return "802/wav/" + CUTS[name][idx]

    for i, (hit, gap) in enumerate(zip(HITS, LEAD, strict=True)):
        yield (
            existing("reports", i % 3),
            hit - gap,
            (0.47, 0.44, 0.58, 0.67, 0.81)[i],
            0.53,
        )
        side = (travel(hit) - 6.4) / 28
        if i < 3:
            yield GLANCES[i], hit, 0.71, side
        elif i == 3:
            yield existing("breaks", 1), hit, 0.86, side
            yield existing("weight"), hit, 0.32, side
        else:
            yield existing("breaks", 2), hit, 0.92, side
            yield WEIGHT, hit, 1.16, side
            yield DEBRIS, hit + 6, 0.46, side
    for key, name in PANELS.items():
        piece = data["loose"][key]
        f = piece["land"]
        pos = -piece["poses"][f - piece["release"]][1]
        yield (
            existing(name),
            f,
            dict(rear=0.58, middle=0.52, forward=0.48, lid=0.49)[key],
            (pos - 6.4) / 28,
        )


RETURNS = ((2105, 0.14), (3401, 0.08), (6886, 0.044))


def cue_start(raw, name):
    level = abs(raw)
    peak = level.max(initial=0)
    if not np.isfinite(peak) or peak <= 0:
        raise ValueError("Empty, silent or invalid cue " + name)
    return int(np.argmax(level > 0.22 * peak))


def mix(data, cuts, view):
    if view not in VIEWS:
        raise ValueError("View")
    if any(not 0 < delay < FRAMES for delay, _ in RETURNS):
        raise ValueError("Return outside mix")
    t = np.arange(FRAMES) / RATE
    clock = t * FPS
    wide = view == "150"
    detail = view == "detail"
    width = 0.32 if wide else 1.0
    pan = (
        np.interp(clock, np.arange(COUNT), [travel(i) for i in range(COUNT)]) - 6.4
    ) / 28
    side = -0.05 if detail else pan * width
    # A moving bed coasts down, then dies out after the vehicle stops.
    move = np.clip((STOP - clock) / 20, 0, 1)
    run = np.clip((STOP + 10 - clock) / 14, 0, 1)
    phase = np.cumsum(0.69 + 0.35 * move)
    if phase[-1] >= len(cuts[MOTOR]):
        raise ValueError("Short engine loop")
    engine = np.interp(phase, np.arange(len(cuts[MOTOR])), cuts[MOTOR])
    audio = stereo(engine * run * (0.23 + 0.23 * move), side)
    audio += stereo(cuts[BEDS["air"]][:FRAMES] * 0.16, 0.0)
    audio += stereo(
        cuts[BEDS["stationary"]][:FRAMES] * (0.08 if detail else 0.14), 0.58 * width
    )
    for name, frame, level, x in score(data):
        raw = cuts[name]
        onset = cue_start(raw, name)
        start = round(frame * RATE / FPS) - onset
        if not 0 <= start < FRAMES:
            raise ValueError(name)
        signal = raw[: FRAMES - start].copy()
        signal[:64] *= np.linspace(0.0, 1.0, 64)
        signal[-96:] *= np.linspace(1.0, 0.0, 96)
        if detail:
            if x > 0:
                level *= 0.62
            else:
                x = min(0.72, 0.22 + x * 0.68)
        audio[start : start + len(signal)] += stereo(signal * level, x * width)
    # Early returns off the shop and the wall, with no change in cue times.
    dry = audio.copy()
    for delay, strength in RETURNS:
        audio[delay:] += dry[:-delay, ::-1] * strength
    if wide:
        for i in range(2):
            audio[:, i] = np.convolve(audio[:, i], np.ones(6) / 6, mode="same")
        audio *= 0.67
    audio *= (np.clip(t * 21, 0, 1) * np.clip((t[-1] - t) * 4.7, 0, 1))[:, None]
    return np.rint(np.tanh(1.37 * audio) * 25000).astype("<i2")


def write(path, pcm):
    if pcm.shape != (FRAMES, 2) or pcm.dtype != "<i2":
        raise ValueError("Expected 48 kHz stereo")
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, FRAMES, "NONE", "NONE"))
        out.writeframes(pcm.tobytes())
