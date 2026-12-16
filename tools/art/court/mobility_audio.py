"""Compare the same contact with a continuing engine or the clatter of falling metal."""

import sys
from pathlib import Path
import wave
import numpy as np

from mobility import (
    TAKES,
    VIEWS,
    FOCUS,
    ANGLE,
    FIRST,
    LAST,
    CONTACT,
    FPS,
    through,
    verify,
)
from junction_audio import RATE, N, cues, engine_loop, sources
from junction_clock import trace, roll, HOUSE, CAB

LENGTH = (LAST - FIRST + 1) * RATE // FPS
OFFSET = FIRST * RATE // FPS


def pan(point):
    return (
        -(point[0] - FOCUS[0]) * np.sin(ANGLE) + (point[1] - FOCUS[1]) * np.cos(ANGLE)
    ) / 23


def positions(events):
    launch = {row["departure"]: pan(row["from_m"]) for row in events}
    impact = {row["contact"]: pan(row["to_m"]) for row in events}
    for frame in (CONTACT, HOUSE[-1], CAB[0], CAB[-1]):
        if frame not in impact:
            raise ValueError(f"Missing contact at frame {frame} for the mobility mix")
    return launch, impact


def score(data, cab, take, release):
    import armour_audio as tank

    launch, impact = positions(trace())
    for name, frame, level, _ in cues(data, cab):
        if "shot_hmg/" in name:
            if frame not in launch:
                raise ValueError(f"Missing departure at frame {frame} for {name}")
            p = launch[frame]
        elif frame in impact:
            p = impact[frame]
        elif name in (tank.DEBRIS, "blast_debris/debris_1", "blast_debris/debris_0"):
            p = impact[HOUSE[-1]] if frame > HOUSE[-1] else impact[CONTACT]
        elif frame >= CAB[0]:
            p = impact[CAB[-1]]
        else:
            p = -0.23 if frame < CONTACT else -0.04
        yield name, frame, level, p
    if take == "hold":
        # Each strip hits once and bounces more quietly. The surrounding
        # debris belongs to the common impact, not to the track audio.
        for i, frame in enumerate(release):
            for step, level in ((0, 1.1), (2, 0.44), (4, 0.17)):
                label = "arch" if (i + step // 2) % 2 == 0 else "door"
                yield (
                    "802/wav/" + tank.CUTS[label][0],
                    frame + step,
                    level,
                    0.08 - 0.18 * i,
                )


def mix(data, cab, cuts, take, h, release):
    from armour_audio import MOTOR, RETURNS, cue_start
    from exchange_audio import BEDS, stereo, foley
    from exchange_timing import FIRST as approach
    from junction_clock import TRUCK

    if take not in TAKES or h not in VIEWS:
        raise ValueError("Unknown take")
    index = np.arange(N)
    clock = index * (FPS / RATE)
    width = 1 if h == 40 else 0.31
    # The same moving bed enters both clips. Leave an idle note on the
    # stopped, living vehicle. A quiet engine alone does not imply a wreck.
    t = np.maximum(0.0, clock - CONTACT)
    coast = (
        np.clip(1 - t / 20, 0, 1)
        if take == "hold"
        else 1 - 0.26 * (t / 7) * np.exp(1 - t / 7)
    )
    travel = np.minimum(0, clock - CONTACT) * 3.15 / FPS - 1.3125
    x = travel + np.where(
        t > 0,
        1.3125 * (1 - coast**2) if take == "hold" else through(t + CONTACT) + 1.3125,
        0,
    )
    bed = engine_loop(cuts[MOTOR], np.cumsum(0.63 + 0.41 * coast))
    sound = stereo(bed * (0.105 + 0.28 * coast), width * (x - 1) / 22)
    track = np.array([roll(f) for f in range(int(clock[-1]) + 2)])
    route = np.interp(clock, np.arange(len(track)), track)
    v = np.interp(clock, np.arange(len(track)), np.gradient(track) * FPS)
    rolling = engine_loop(cuts[BEDS["moving"]], np.cumsum(0.67 + 0.053 * v))
    gain = np.clip((route + 46) / 36, 0.09, 1) * np.clip((TRUCK + 56 - clock) / 6, 0, 1)
    sound += stereo(rolling * (0.23 + 0.022 * v) * gain, width * (route - 18) / 25)
    sound += stereo(engine_loop(cuts[BEDS["stationary"]], index) * 0.13, width * -0.34)
    sound += stereo(engine_loop(cuts[BEDS["air"]], index) * 0.145, 0)
    start = (TRUCK + approach) * RATE // FPS
    sound[start:] += stereo(foley(cab)[: N - start] * 1.58, -0.76 * width)
    for name, frame, gain, side in score(data, cab, take, release):
        raw = cuts[name]
        onset = cue_start(raw, name)
        at = round(frame * RATE / FPS) - onset
        if not 0 <= at < N:
            raise ValueError(name)
        clip = raw[: N - at].copy()
        age = np.maximum(0, np.arange(len(clip)) - onset) / RATE
        if "shot_hmg/" in name:
            clip *= 1.36 * np.exp(-np.maximum(0, age - 0.047) * 34)
        elif "blast_medium/" in name:
            clip *= np.exp(-np.maximum(0, age - 0.32) * 1.67)
        elif "blast_debris/" in name:
            clip *= np.exp(-np.maximum(0, age - 0.59) * 1.5)
        elif "hit_bounce/" in name or "impact_metal/" in name:
            clip *= 1.19 * np.exp(-np.maximum(0, age - 0.115) * 8)
        clip[:48] *= np.linspace(0, 1, 48)
        clip[-96:] *= np.linspace(1, 0, 96)
        sound[at : at + len(clip)] += stereo(clip * gain, side * width)
    dry = sound.copy()
    for delay, weight in RETURNS:
        sound[delay:] += dry[:-delay, ::-1] * weight
    if h == 150:
        for ch in range(2):
            sound[:, ch] = np.convolve(sound[:, ch], np.ones(6) / 6, mode="same")
        sound *= 0.68
    sound = sound[OFFSET : OFFSET + LENGTH]
    sound[:960] *= np.linspace(0, 1, 960)[:, None]
    sound[-4800:] *= np.linspace(1, 0, 4800)[:, None]
    return np.rint(np.tanh(1.44 * sound) * 25000).astype("<i2")


def check_pair(a, b):
    shared = (CONTACT - FIRST) * RATE // FPS
    if not np.array_equal(a[:shared], b[:shared]) or np.array_equal(
        a[-RATE:], b[-RATE:]
    ):
        raise ValueError("Different approach or identical finish")


def record(organic, work, armour, street):
    kit = organic / "Mobility"
    timings = verify(kit / "Kit")["contact_frames"]
    bundle = sources(organic, work, armour, street)
    for h in VIEWS:
        both = []
        for take in TAKES:
            pcm = mix(*bundle, take, h, timings)
            both.append(pcm)
            with wave.open(str(kit / f"{take}{h}.wav"), "wb") as out:
                out.setparams((2, 2, RATE, LENGTH, "NONE", "NONE"))
                out.writeframes(pcm.tobytes())
            print(h, take, abs(pcm).max(), round(pcm.std()))
        check_pair(*both)


if __name__ == "__main__":
    record(*(Path(path).resolve() for path in sys.argv[1:]))
