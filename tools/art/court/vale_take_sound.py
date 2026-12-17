"""Keep the existing stereo take and add the contact sounds of the new geometry."""

import json
from pathlib import Path
import sys
import numpy as np
from junction_audio import sources, mix, write, RATE, N
from junction_review import audio
from junction_clock import FPS, STREET, VIEWS
from mobility import verify
from vale_take_clock import FALL, validate


def place(bus, start, stereo):
    offset = round(start * RATE / FPS)
    if offset < 0 or offset >= len(bus) or stereo.ndim != 2 or stereo.shape[1] != 2:
        raise ValueError("Invalid stereo placement")
    length = min(len(stereo), len(bus) - offset)
    bus[offset : offset + length] += stereo[:length]


def hardware(bus, release, cuts):
    from exchange_audio import CUTS, stereo
    from armour_audio import cue_start

    for i, frame in enumerate(release):
        for step, amount in ((0, 0.66), (2, 0.21), (4, 0.09)):
            # Offset the source transient to the frame, including any leading silence.
            name = "802/wav/" + CUTS["arch" if (i + step // 2) % 2 == 0 else "door"][0]
            raw = cuts[name]
            offset = cue_start(raw, name)
            hit = raw[offset : offset + RATE // 2]
            env = np.exp(-np.arange(len(hit)) * 13 / RATE)
            place(
                bus, frame + step, stereo(hit * env * amount * 18000, 0.42 - 0.11 * i)
            )


def bed(organic, cuts, street, *, variant="mobility"):
    from grit_audio import landings
    from grit_kit import points, check
    from slate_audio import landings as tiles
    from slate_clock import CUES, COUNT

    check(organic / "Grit")
    bus = np.zeros((N, 2))
    for cue in ("road", "verge"):
        rows = points(organic / "Grit", cue)
        place(bus, STREET, landings(rows, cue, N))
    release = verify(organic / variant.title() / "Kit", variant=variant)[
        "contact_frames"
    ]
    hardware(bus, release, cuts)
    # The original take contains one roof collapse. No second contact.
    motion = json.loads((street / "slate_motion.json").read_bytes())
    room = np.zeros((COUNT * RATE // FPS, 2))
    tiles(room, [motion["batches"][0], {"land_s": []}])
    place(bus, FALL - CUES[1], room)
    return bus


def overlay(pcm, bus, h):
    if (
        pcm.shape != (N, 2)
        or bus.shape != pcm.shape
        or not np.isfinite(bus).all()
        or h not in VIEWS
    ):
        raise ValueError("Layer or camera")
    wet = bus.copy()
    if h == 150:
        # Narrow the field and roll off sharp transients on the far camera.
        window = np.hanning(21)
        mid = wet.mean(axis=1)
        for ch in wet.T:
            ch[:] = (
                np.convolve(ch * 0.31 + mid * 0.69, window / window.sum(), mode="same")
                * 0.53
            )
    peak = np.max(np.abs(wet))
    if peak <= 0:
        raise ValueError("Missing surface layer")
    # Preserve the rest of the guide sample for sample.
    scale = min(1.0, 6500.0 / peak)
    return np.rint(pcm + wet * scale).astype("<i2")


def retime(previous, current):
    from aftermath_clock import MIX_IN, MIX_OUT

    # Mixing normalises the surface bus. Restrict any gain change to the
    # two new arrivals, including the far camera's symmetric 21-tap filter.
    samples = np.arange(N) * FPS / RATE
    fade = np.clip(np.minimum(samples - MIX_IN, MIX_OUT - samples), 0, 1)
    return np.rint(previous * (1 - fade[:, None]) + current * fade[:, None]).astype(
        "<i2"
    )


def render(organic, work, vehicles, street, *, variant="mobility"):
    validate()
    data, cab, cuts = sources(organic, work, vehicles, street)
    layer = bed(organic, cuts, street, variant=variant)
    for h in VIEWS:
        base = mix(data, cab, cuts, h)
        previous = audio(organic / "Junction" / f"{h}.wav")
        if not np.array_equal(base, previous):
            raise ValueError("Different timing guide")
        new = overlay(base, layer, h)
        if variant == "aftermath":
            new = retime(audio(organic / "ValeTake" / f"{h}.wav"), new)
        path = (
            organic
            / ("ValeTake" if variant == "mobility" else "Aftermath")
            / f"{h}.wav"
        )
        write(path, new)
        if not np.array_equal(new, audio(path)):
            raise ValueError("Audio readback")
        delta = abs(new.astype(float) - base)
        print(
            h,
            "peak",
            np.max(abs(new)),
            "delta",
            delta.max(),
            "first sample",
            np.flatnonzero(delta.max(axis=1))[0],
        )


if __name__ == "__main__":
    organic, work, vehicles, street = [
        Path(arg).resolve(strict=True) for arg in sys.argv[1:]
    ]
    render(organic, work, vehicles, street)
