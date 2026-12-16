"""Private listening guide, mixed from the existing #802 cuts. No new assets."""

import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np

from street_timing import BEATS, FRAMES, FPS

RATE = 48000
LENGTH = RATE * FRAMES // FPS
# First audible transient offsets measured in the prepared audio files.
# The rush ends at the visual cue. The falling-stone sounds continue after.
TRACKS = (
    ("amb_village/loop_a", None, 0, 0.082, 0),
    ("incoming_heavy/rush_0", "road", -1.97, 0.195, -0.21),
    ("blast_small/mid/single/small_0", "road", -0.008, 0.84, 0.21),
    ("impact_asphalt/asphalt_0", "road", -0.010, 0.54, 0.22),
    ("blast_debris/debris_1", "road", 0.04, 0.23, 0.26),
    ("blast_medium/mid/single/medium_0", "verge", -0.030, 0.82, 0.18),
    ("impact_soil/soil_0_0", "verge", -0.010, 0.73, 0.19),
    ("incoming_heavy/rush_1", "facade", -1.97, 0.185, 0.03),
    ("blast_medium/close/single/medium_0", "facade", -0.030, 0.96, -0.07),
    ("impact_plaster/plaster_1", "facade", -0.01, 0.64, -0.055),
    ("blast_debris/debris_0", "fall", -0.02, 0.83, -0.12),
    ("blast_debris/debris_1", "fall", 0.49, 0.53, -0.04),
)


def read_track(path):
    with wave.open(str(path), "rb") as source:
        if source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError(path)
        hz = source.getframerate()
        data = (
            np.frombuffer(source.readframes(source.getnframes()), dtype="<i2") / 32768.0
        )
    if hz != RATE:
        data = np.interp(
            np.arange(0, len(data) - 1, hz / RATE), np.arange(len(data)), data
        )
    if len(data) < RATE // 10 or np.max(np.abs(data)) < 0.001:
        raise ValueError(path)
    return data


def mix(root):
    bus = np.zeros((LENGTH, 2))
    sources = {}
    for stem, beat, offset, gain, pan in TRACKS:
        path = root / (stem + ".wav")
        data = read_track(path)
        sources[stem] = hashlib.sha256(path.read_bytes()).hexdigest()
        at = round((BEATS.get(beat, 0) / FPS + offset) * RATE)
        start = max(at, 0)
        sound = data[start - at :][: LENGTH - start].copy()
        # Short ramps also cover the rush cropped by the start of the film.
        fade = min(len(sound) // 2, 144)
        if not fade:
            raise ValueError(stem)
        sound[:fade] *= np.linspace(0, 1, fade)
        sound[-fade:] *= np.linspace(1, 0, fade)
        bus[start : start + len(sound)] += (
            sound[:, None] * gain * np.sqrt([1 - pan, 1 + pan])
        )
    bus[-RATE // 3 :] *= np.linspace(1, 0, RATE // 3)[:, None]
    pcm = np.rint(bus * (26000 / np.max(np.abs(bus)))).astype("<i2")
    for frame in BEATS.values():
        i = frame * RATE // FPS
        if np.max(np.abs(pcm[i : i + RATE // 8])) < 1200:
            raise ValueError("Missing contact " + str(frame))
    return pcm, sources


def save_audio(root, dest):
    pcm, sources = mix(root)
    if sources != json.loads(Path(__file__).with_suffix(".json").read_text()):
        raise ValueError("Changed sound sources")
    with wave.open(str(dest), "wb") as output:
        output.setparams((2, 2, RATE, LENGTH, "NONE", "NONE"))
        output.writeframes(pcm.tobytes())


if __name__ == "__main__":
    save_audio(Path(sys.argv[1]), Path(sys.argv[2]))
