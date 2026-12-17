"""Add short, attenuated landing sounds to the existing stereo guide."""

import json
import wave
import numpy as np

from street_audio import mix, RATE
from street_timing import BEATS, FPS
from street_verify import HERE
from grit_layout import CUES


def landings(rows, cue, size):
    rng = np.random.default_rng(916 if cue == "road" else 975)
    earth = cue == "verge"
    # Thin the most prominent clumps to a small number of distinct contacts.
    # Do not play a separate click for each speck.
    order = np.argsort(-rows[0, :, 0], kind="stable")
    chosen = order[: 54 if earth else 76]
    bus = np.zeros((size, 2))
    for k in chosen:
        radius, _, end = rows[0, k]
        t = np.arange(4800) / RATE
        start = round(float(BEATS[cue] + end) * RATE / FPS)
        if start < 0 or start + len(t) > size:
            raise ValueError("Landing outside sound bed")
        freq = rng.uniform(85, 237) if earth else rng.uniform(408, 2184)
        burst = rng.normal(size=len(t))
        if earth:
            burst = np.convolve(burst, np.hanning(28) / 5, mode="same")
        tick = np.sin(2 * np.pi * freq * t) * np.exp(-t * rng.uniform(80, 190))
        body = burst * np.exp(-t * (125 if earth else 242))
        sample = body + tick * (0.52 if earth else 0.88)
        sample *= np.minimum(1, t * 5500) * np.minimum(1, (0.1 - t) * 80)
        pan = np.clip(0.18 + rows[int(end), k, 0] * 0.035, -0.56, 0.56)
        bus[start : start + len(t)] += (
            sample[:, None] * np.sqrt([1 - pan, 1 + pan]) * radius
        )
    return bus * (14900 if earth else 10600)


def sound(folder, wav, fields, far):
    original, pins = mix(folder)
    if pins != json.loads((HERE / "street_audio.json").read_bytes()):
        raise ValueError("Changed source recordings")
    wet = original.astype(float)
    for cue in CUES:
        layer = landings(fields[cue][1], cue, len(wet))
        if far:
            window = np.hanning(19)
            for channel in layer.T:
                channel[:] = (
                    np.convolve(channel, window / window.sum(), mode="same") * 0.51
                )
        wet += layer
    if not np.isfinite(wet).all() or np.abs(wet).max() > 31500:
        raise ValueError("Invalid mix")
    data = np.rint(wet).astype("<i2")
    with wave.open(str(wav), "wb") as out:
        out.setparams((2, 2, RATE, len(data), "NONE", "NONE"))
        out.writeframes(data.tobytes())
