"""An offline stereo listening guide using registered game cuts and procedural foley."""

import json
import wave

import numpy as np

from bodywork_rules import FPS
from cab_fire import IGNITE
from exchange_check import HERE, digest
from exchange_timing import COUNT, FIRST, frame, path, travel

RATE = 48000
SAMPLES = COUNT * RATE // FPS
BEDS = {
    "moving": "353/wav2/engine_wheeled_heavy/loop_a",
    "stationary": "802/wav/engine_tracked_medium/loop_a",
    "air": "802/wav/amb_village/loop_a",
}
CUTS = {
    "reports": ["shot_hmg/mid/single/hmg_" + str(i) for i in (0, 1, 2)],
    "breaks": ["impact_metal/metal_a_2", "hit_soft/soft_b_1", "hit_pen/pen_1"],
    "door": ["impact_metal/metal_b_2"],
    "arch": ["impact_metal/metal_a_0"],
    "mirror": ["impact_metal/metal_a_1"],
    "road": ["impact_asphalt/asphalt_2"],
    "weight": ["blast_small/mid/single/small_0"],
}
STEMS = sorted(
    [*BEDS.values()] + ["802/wav/" + cut for bank in CUTS.values() for cut in bank]
)


def load(path):
    with wave.open(str(path), "rb") as src:
        if src.getnchannels() != 1 or src.getsampwidth() != 2:
            raise ValueError("Expected a prepared mono cut")
        rate = src.getframerate()
        a = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2") / 32768.0
    if rate != RATE:
        a = np.interp(np.arange(0, len(a) - 1, rate / RATE), np.arange(len(a)), a)
    if not a.size or np.max(abs(a)) < 0.001:
        raise ValueError("Empty audio")
    return a


def read_bank(work):
    pins = json.loads((HERE / "exchange_audio.json").read_bytes())
    bank = {}
    for stem in STEMS:
        p = work / (stem + ".wav")
        if digest(p) != pins[stem]:
            raise ValueError("Changed source " + stem)
        bank[stem] = load(p)
    return bank


def foley(take):
    """Tiny ringing fragments and a slower, noisy burn under the recorded impacts."""
    rng = np.random.default_rng(916)
    t = np.arange(SAMPLES) / RATE
    glass = np.zeros(SAMPLES)
    for i in range(93):
        at = take["cues"][0]["contact"] / FPS + rng.random() ** 2 * 0.71
        offset = round(at * RATE)
        u = np.arange(4200) / RATE
        fall = rng.uniform(34, 103)
        f = rng.uniform(2520, 9840)
        glass[offset : offset + len(u)] += (
            np.sin(2 * np.pi * f * u) * np.exp(-fall * u) * rng.uniform(0.008, 0.039)
        )
    if take["take"] == "moving":
        return glass
    warm = np.clip((t - (IGNITE - FIRST) / FPS) * 0.68, 0.0, 1.0)
    raw = rng.standard_normal(SAMPLES)
    rumble = np.convolve(raw, np.ones(120) / 120, mode="same")
    hiss = np.convolve(raw, np.ones(9) / 9, mode="same")
    envelope = np.interp(t, np.linspace(0, t[-1], 76), rng.uniform(0.41, 1.0, 76))
    for offset in rng.integers(0, SAMPLES - 500, 94):
        decay = np.exp(-np.arange(500) / 89)
        hiss[offset : offset + 500] += (
            rng.standard_normal(500) * decay * rng.uniform(0.52, 3.31)
        )
    return glass + warm * (rumble * 0.51 + hiss * 0.047) * envelope


def stereo(samples, pan):
    p = np.clip(pan, -0.85, 0.85)
    return np.column_stack([samples * np.sqrt(1 - p), samples * np.sqrt(1 + p)])


def mix(take, bank, height):
    if height not in (40, 150):
        raise ValueError(height)
    moving = take["take"] == "moving"
    t = np.arange(SAMPLES) / RATE
    clock = np.arange(COUNT)
    # Follow the visible truck continuously. The two mixes share the same clock.
    pan_width = 1.0 if height == 40 else 0.34
    route = np.array([path(frame(i), moving)[:2] for i in clock])
    pan = pan_width * np.interp(
        t * FPS, clock, (route[:, 0] + 0.12 * route[:, 1] - 5.78) / 28
    )
    speed = np.interp(
        t * FPS,
        clock,
        [
            FPS * (travel(frame(i), moving) - travel(frame(i) - 1, moving))
            for i in clock
        ],
    )
    wheel = bank[BEDS["moving"]]
    phase = np.cumsum(0.68 + speed * 0.052)
    if phase[-1] >= len(wheel):
        raise ValueError("Engine bed too short")
    motor = np.interp(phase, np.arange(len(wheel)), wheel)
    running = (
        1.0
        if moving
        else np.clip((take["cues"][-1]["contact"] / FPS + 0.24 - t) * 4, 0.0, 1.0)
    )
    output = stereo(motor * (0.243 + speed * 0.025) * running, pan)
    output += stereo(bank[BEDS["stationary"]][:SAMPLES] * 0.137, 0.56 * pan_width)
    output += stereo(bank[BEDS["air"]][:SAMPLES] * 0.128, 0.0)
    output += stereo(foley(take), -0.18 * pan_width)

    def add(key, idx, when, level, side):
        cut = bank["802/wav/" + CUTS[key][idx]]
        onset = np.argmax(abs(cut) > np.max(abs(cut)) * 0.21)
        begin = round(when * RATE / FPS) - onset
        if not 0 <= begin < SAMPLES:
            raise ValueError("Sound falls outside the film")
        samples = cut[: SAMPLES - begin].copy()
        samples[:48] *= np.linspace(0, 1, 48)
        samples[-96:] *= np.linspace(1, 0, 96)
        output[begin : begin + len(samples)] += stereo(
            samples * level, pan_width * side
        )

    for index, cue in enumerate(take["cues"]):
        add("reports", index, cue["departure"], (0.64, 0.57, 0.76)[index], 0.51)
        if cue["visible_on"] == "truck":
            add("breaks", index, cue["contact"], (0.69, 0.97, 0.93)[index], -0.172)
        else:
            add("road", 0, cue["contact"], 0.81, -0.118)
        if index == 2:
            add("weight", 0, cue["contact"], 0.39 if moving else 0.54, -0.11)
    for key, item in take["pieces"].items():
        add(key, 0, item["land"], dict(arch=0.43, mirror=0.18, door=0.51)[key], -0.173)
    # A short, asymmetric room return from the buildings beside the road.
    dry = output.copy()
    for gap, gain in ((1751, 0.113), (2944, 0.082), (5510, 0.049)):
        output[gap:] += gain * dry[:-gap, ::-1]
    if height == 150:
        # Keep time alignment with the 40 m study when switching tracks.
        for channel in range(2):
            output[:, channel] = np.convolve(
                output[:, channel], np.ones(5) / 5, mode="same"
            )
        output *= 0.74
    output *= (
        np.clip(t * 20, 0.0, 1.0)[:, None] * np.clip((t[-1] - t) * 5, 0.0, 1.0)[:, None]
    )
    return np.rint(24576 * np.tanh(1.65 * output)).astype("<i2")


def write(path, pcm):
    if pcm.shape != (SAMPLES, 2) or pcm.dtype != "<i2":
        raise ValueError("Wrong sound format")
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, SAMPLES, "NONE", "NONE"))
        out.writeframes(pcm.tobytes())
