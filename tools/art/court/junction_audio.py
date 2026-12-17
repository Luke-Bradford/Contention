"""A synchronous 48 kHz listening guide. No new recordings and no game audio changes."""

from hashlib import sha256
from pathlib import Path
import json
import sys
import wave
import numpy as np
from junction_clock import COUNT, FPS, STREET, TRUCK, VIEWS, trace, roll

RATE = 48000
N = RATE * COUNT // FPS


def engine_loop(raw, phase):
    """Allow a short bed to run through a held ending without a hard join."""
    overlap = RATE // 4
    if len(raw) <= overlap * 2:
        raise ValueError("Short bed")
    length = len(raw) - overlap
    index = phase % length
    a = np.arange(len(raw))
    weight = np.clip(index / overlap, 0, 1)
    return np.interp(index, a, raw) * weight + np.interp(index + length, a, raw) * (
        1 - weight
    )


def sources(organic, work, vehicles, street):
    sys.path[:0] = [str(vehicles), str(street)]
    import armour_audio as vehicle
    import armour_motion
    import street_audio as building
    from exchange_check import load_cues

    cuts = vehicle.bank(work)
    pins = json.loads((street / "street_audio.json").read_bytes())
    for name in {row[0] for row in building.TRACKS}:
        path = work / "802/wav" / (name + ".wav")
        if sha256(path.read_bytes()).hexdigest() != pins[name]:
            raise ValueError("Changed street cut " + name)
        cuts[name] = building.read_track(path)
    data = armour_motion.verify(organic / "Armour/Bodywork")
    cab = load_cues(organic / "Exchange")["stopped"]
    return data, cab, cuts


def cues(data, cab):
    import armour_audio as vehicle
    import exchange_audio as truck
    import street_audio as building
    from exchange_timing import FIRST

    # A single passing source on the right. The other sounds stay on the
    # left, centre or right with the receiving surfaces.
    for i, e in enumerate(trace()):
        a = e["from_m"]
        pan = ((a[0] - 500) * 0.33 + (a[1] - 574) * 0.94) / 23
        level = [0.43, 0.38, 0.51, 0.64, 0.53, 0.69, 0.76, 0.78, 0.44, 0.57, 0.71][i]
        yield "802/wav/" + truck.CUTS["reports"][i % 3], e["departure"], level, pan
    for name, frame, level, pan in vehicle.score(data):
        if "shot_hmg/" not in name:
            yield name, frame, level, 0.15 + pan
    for name, beat, delay, level, pan in building.TRACKS:
        if not beat or name.startswith("incoming"):
            continue
        at = STREET + building.BEATS[beat] + max(0, delay) * FPS
        yield (
            name,
            at,
            level,
            dict(road=-0.05, verge=0.12, facade=-0.16, fall=-0.16)[beat],
        )
    for index, row in enumerate(cab["cues"]):
        frame = TRUCK + FIRST + row["contact"]
        yield (
            "802/wav/" + truck.CUTS["breaks"][index],
            frame,
            (0.75, 0.86, 0.98)[index],
            -0.46,
        )
        if index == 2:
            yield "802/wav/" + truck.CUTS["weight"][0], frame, 0.54, -0.38
    for key, item in cab["pieces"].items():
        yield (
            "802/wav/" + truck.CUTS[key][0],
            TRUCK + FIRST + item["land"],
            dict(mirror=0.21, arch=0.41, door=0.57)[key],
            -0.36,
        )


def mix(data, cab, cuts, height):
    import armour_audio as vehicle
    import exchange_audio as truck
    from exchange_audio import BEDS, stereo
    from exchange_timing import FIRST

    if height not in VIEWS:
        raise ValueError(height)
    width = 1 if height == 40 else 0.31
    index = np.arange(N)
    t = index / RATE
    clock = t * FPS
    stop = vehicle.STOP
    coast = np.clip((stop - clock) / 20, 0, 1)
    track = engine_loop(cuts[vehicle.MOTOR], np.cumsum(0.68 + 0.37 * coast))
    pan = np.interp(clock, [0, stop], [-0.09, 0.39])
    sound = stereo(
        track * (0.23 + 0.2 * coast) * np.clip((stop + 9 - clock) / 13, 0, 1),
        width * pan,
    )
    x = np.array([roll(i) for i in range(COUNT)])
    route = np.interp(clock, np.arange(COUNT), x)
    v = np.interp(clock, np.arange(COUNT), np.gradient(x) * FPS)
    wheeled = engine_loop(cuts[BEDS["moving"]], np.cumsum(0.67 + 0.053 * v))
    level = np.clip((route + 46) / 36, 0.09, 1) * np.clip(
        (TRUCK + 56 - clock) / 6, 0, 1
    )
    sound += stereo(wheeled * (0.23 + 0.022 * v) * level, width * (route - 8) / 22)
    sound += stereo(engine_loop(cuts[BEDS["stationary"]], index) * 0.116, width * 0.45)
    sound += stereo(engine_loop(cuts[BEDS["air"]], index) * 0.13, 0)
    start = (TRUCK + FIRST) * RATE // FPS
    sound[start:] += stereo(truck.foley(cab)[: N - start] * 1.58, -0.36 * width)
    for name, frame, gain, side in cues(data, cab):
        raw = cuts[name]
        onset = vehicle.cue_start(raw, name)
        at = round(frame * RATE / FPS) - onset
        if not 0 <= at < N:
            raise ValueError("Sound outside take " + name)
        clip = raw[: N - at].copy()
        # The prepared reports contain a sustained rattle. Keep the initial
        # transient for each visible flash. Long tails would invent extra cues
        # and mask the glass, metal landings and first crackle.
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
        sound[at : at + len(clip)] += stereo(clip * gain, width * side)
    dry = sound.copy()
    for delay, weight in vehicle.RETURNS:
        sound[delay:] += dry[:-delay, ::-1] * weight
    if height == 150:
        for ch in range(2):
            sound[:, ch] = np.convolve(sound[:, ch], np.ones(6) / 6, mode="same")
        sound *= 0.68
    sound *= (np.clip(t * 22, 0, 1) * np.clip((t[-1] - t) * 5.5, 0, 1))[:, None]
    return np.rint(np.tanh(1.44 * sound) * 25000).astype("<i2")


def write(path, pcm):
    if pcm.shape != (N, 2) or pcm.dtype != "<i2":
        raise ValueError("Expected stereo")
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 2, RATE, N, "NONE", "NONE"))
        out.writeframes(pcm.tobytes())


if __name__ == "__main__":
    organic, work, vehicles, street = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    bundle = sources(organic, work, vehicles, street)
    for h in VIEWS:
        pcm = mix(*bundle, h)
        print(h, "peak", abs(pcm).max(), "RMS", np.mean(pcm.astype(float) ** 2) ** 0.5)
        write(organic / "Junction" / f"{h}.wav", pcm)
