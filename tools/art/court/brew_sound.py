"""Private sound guide for the six-second tank study. Use verified game cuts."""

from pathlib import Path
import sys
import wave

import numpy as np

from armour_audio import bank, BEDS, MOTOR, WEIGHT, DEBRIS, cue_start
from exchange_audio import RATE, stereo
from vale_break_film import add_clip

N = 6 * RATE


def mix(cuts, height, landing, plate=None, turret=None):
    if height not in (18, 40, 150):
        raise ValueError("Expected camera height 18, 40 or 150")
    if turret is None:
        if landing is None or not 90 <= landing < 115:
            raise ValueError("Expected first ground contact frame in [90, 115)")
    elif landing is not None or not turret.impacts:
        raise ValueError("Solved sound requires turret impacts instead of a fixed frame")
    t = np.arange(N) / RATE
    pan = 40 / height
    out = stereo(0.082 * cuts[BEDS["air"]][:N], 0.0)
    out += stereo(0.36 * cuts[MOTOR][:N] * np.interp(t, [0, 0.82, 1.1], [1.0, 0.95, 0.0]), 0.06 * pan)

    def hit(name, frame, power, side):
        raw = cuts[name]
        at = max(0, cue_start(raw, name) - 240)
        add_clip(out, frame * (RATE // 30), stereo(raw[at:] * power, side * pan))

    hit("802/wav/hit_pen/pen_1", 25, 1.08, -0.035)
    hit("802/wav/impact_metal/metal_a_2", 26, 0.37, -0.038)
    hit(WEIGHT, 30, 1.31, 0.075)
    hit(DEBRIS, 37, 0.75, 0.015)
    if turret is not None:
        from keel_take import RATE as ticks
        for tick, impulse, x, *_ in turret.impacts:
            gain = min(1., (impulse / 600.)**.5)
            side = max(-.78, min(.78, x*.00036*pan))
            for name, scale in (("802/wav/impact_metal/metal_b_2", .57),
                                ("802/wav/blast_small/mid/single/small_0", .46*gain)):
                raw = cuts[name]
                at = round((1. + tick / ticks)*RATE) - cue_start(raw, name)
                add_clip(out, at, stereo(raw * (scale*gain), side))
    else:
        hit("802/wav/impact_metal/metal_b_2", landing, 0.57, -0.31)
        hit("802/wav/blast_small/mid/single/small_0", landing, 0.46, -0.31)
        hit("802/wav/impact_metal/metal_a_0", landing + 3, 0.2, -0.31)
    if plate:
        for j, (tick, impulse, x, _, _) in enumerate(plate.impacts):
            name = "802/wav/impact_metal/" + ("metal_b_2", "metal_a_0", "metal_a_2")[j % 3]
            raw = cuts[name]
            # Line up the measured onset to the 120 Hz support impulse.
            at = round((25 / 30 + tick / 120) * RATE) - cue_start(raw, name)
            pan_at_contact = max(-.78, min(.78, x * .00044 * pan))
            add_clip(out, at, stereo(raw * min(.87, impulse * .0022), pan_at_contact))
    rng = np.random.default_rng(916)
    noise = rng.standard_normal(N)
    rumble = 0.86 * np.convolve(noise, np.ones(220) / 220, mode="same")
    rumble += 0.053 * np.convolve(noise, np.ones(12) / 12, mode="same")
    for start in rng.integers(RATE, N, 133):
        add_clip(
            rumble, start, rng.uniform(0.02, 0.19) * rng.standard_normal(950) * np.exp(-np.arange(950) / 145)
        )
    envelope = np.interp(t, [0.0, 1.0, 1.08, 2.1, 3.7, 5.95], [0.0, 0.0, 1.15, 0.52, 0.31, 0.46])
    out += stereo(rumble * envelope, 0.07 * pan)
    dry = out.copy()
    for delay, level in ((2731, 0.19), (4321, 0.124), (8872, 0.081), (13572, 0.054)):
        add_clip(out, delay, dry[:, ::-1] * level)
    if height == 150:
        for channel in range(2):
            out[:, channel] = 0.62 * np.convolve(out[:, channel], np.ones(5) / 5, mode="same")
    fade = np.interp(t, [0.0, 0.11, 5.62, 6.0], [0.0, 1.0, 1.0, 0.0])
    return np.rint(26300 * np.tanh(1.45 * out) * fade[:, None]).astype("<i2")


def inputs(contact, *paths):
    """Fixed frame [panel directory] or solved panel-directory turret-file."""
    if contact == "solved":
        if len(paths) != 2:
            raise ValueError("solved requires the panel trace directory followed by the turret trace file")
        return None, Path(paths[0]), Path(paths[1])
    if len(paths) > 1:
        raise ValueError("A fixed contact frame accepts only an optional panel trace directory")
    return int(contact), Path(paths[0]) if paths else None, None


if __name__ == "__main__":
    from ardent_take import Take
    from keel_take import Landing

    work, dest, *args = sys.argv[1:]
    landing, directory, file = inputs(*args)
    plate = Take(directory) if directory is not None else None
    turret = Landing(file) if file is not None else None
    sources = bank(Path(work))
    Path(dest).mkdir(parents=True, exist_ok=True)
    for h in (18, 40, 150):
        with wave.open(str(Path(dest) / f"Brew{h}.wav"), "wb") as f:
            f.setparams((2, 2, RATE, 0, "NONE", ""))
            f.writeframes(mix(sources, h, landing, plate, turret).tobytes())
