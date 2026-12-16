"""Offline moving armour study. All distances are in the illustration's local metres."""

from hashlib import sha256
import json
from math import hypot, isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "4bfb9d3c4ca19ac79e49c44938e2608c7a75c0bff4b0476af60be2c993cbb434"
REGION = (350, 150, 580, 360)
FPS = 24
COUNT = 168
# First three are glancing paint marks. Then a panel drops. The last breaks a group.
HITS = (26, 30, 35, 55, 82)
LEAD = (2, 2, 2, 2, 3)
RELEASE = dict(rear=55, middle=82, forward=83, lid=84)
GROUPS = dict(
    rear=((514, 615),),
    middle=((615, 716),),
    forward=((716, 817),),
    lid=((1150, 1208), (7656, 7758)),
)
PAINT = ((-0.48, 1.14), (-1.17, 1.26), (-1.84, 1.03))
SPEED = 3.15
BRAKE = 82
STOP = 102


def travel(f):
    remaining = max(0, STOP - f)
    if f < BRAKE:
        return SPEED * (f - BRAKE - (STOP - BRAKE) / 2) / FPS
    return -SPEED * remaining**2 / (2 * FPS * (STOP - BRAKE))


def partition(count):
    parts = {}
    fixed = set(range(count))
    for name, seams in GROUPS.items():
        piece = {i for start, stop in seams for i in range(start, stop)}
        if not piece or not piece <= fixed:
            raise ValueError("Invalid panel split")
        fixed -= piece
        parts[name] = piece
    return dict(frame=fixed, **parts)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def validate_motion(data, records):
    if (
        data["fps"] != FPS
        or data["count"] != COUNT
        or data["first_frame"] != 0
        or data["presentation_only"] is not True
    ):
        raise ValueError("Wrong clock")
    if set(data["loose"]) != set(RELEASE) or len(data["body"]) != COUNT:
        raise ValueError("Missing tracks")
    for i, row in enumerate(data["body"]):
        if row != [0, round(-travel(i), 6), 0, 0, 0, 0, 1]:
            raise ValueError("Body travel")
    for name, start in RELEASE.items():
        track = data["loose"][name]
        rows = track["poses"]
        if (
            track["release"] != start
            or len(rows) != COUNT - start
            or not start < track["land"] < COUNT - 12
        ):
            raise ValueError("Release or landing time")
        if rows[-12:] != [rows[-1]] * 12:
            raise ValueError("Drifting debris")
        bind = records[name]["bind"]
        if any(
            len(v) != 7 or not all(map(isfinite, v)) or abs(hypot(*v[3:]) - 1) > 2e-5
            for v in rows
        ):
            raise ValueError("Invalid pose")
        initial = bind.copy()
        initial[1] -= travel(start)
        if max(abs(a - b) for a, b in zip(initial, rows[0], strict=True)) > 2e-5:
            raise ValueError("Discontinuous release")


def verify(folder):
    record = json.loads((HERE / "armour_parts.json").read_bytes())
    if (
        json.loads((folder / "armour_parts.json").read_bytes()) != record
        or record["source"] != SOURCE
    ):
        raise ValueError("Different armour kit")
    parts = record["parts"]
    if set(parts) != {"frame", "scrape", *RELEASE}:
        raise ValueError("Missing part")
    for key, item in parts.items():
        name = "SM_adc_mbt_cladding_" + key
        if (
            item["mesh"] != name
            or digest(folder / (name + ".fbx")) != item["sha256"]
            or digest(folder / (name + ".json")) != item["meta"]
        ):
            raise ValueError("Unexpected mesh " + key)
    path = folder / "motion.json"
    if digest(path) != record["motion"]:
        raise ValueError("Different motion")
    data = json.loads(path.read_bytes())
    validate_motion(data, parts)
    return data
