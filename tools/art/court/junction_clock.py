"""One continuous art timeline. Nothing here drives gameplay."""

import json
from math import exp, sin, isfinite
from pathlib import Path
from functools import cache

HERE = Path(__file__).resolve().parent
FPS = 24
COUNT = 264
TRUCK = 111
STREET = 20
ARMOUR = (26, 30, 35, 55, 82)
HOUSE = (44, 72, 104)
CAB = (128, 145, 161)
VIEWS = (40, 150)
SKIES = ("sun", "cloud")
REGION = (184, 130, 760, 478)
CENTRE = (500.0, 574.1, 12.0)
ANGLE = -0.335
# Frozen game camera for offline checks. Confirm against game_camera at render.
BACK = {40: 44.1482275, 150: 113.9315564}
LENS = 38.60112457


# Illustration only. Offset from the stopped truck along the lane.
def roll(f):
    t = f - TRUCK
    if t < -23:
        return -10.9 + (t + 23) * 21.8 / 73
    return -10.9 * (max(0, 50 - t) / 73) ** 2


def released(f, when):
    if f < when:
        return roll(f)
    v = (roll(when + 0.01) - roll(when - 0.01)) * FPS / 0.02
    t = min((f - when) / FPS, 1.12)
    return roll(when) + v * t * (1 - t / 2.24)


@cache
def beats():
    events = [
        (key, end - delay, end)
        for key, ends, gaps in (
            ("armour", ARMOUR, (2, 2, 2, 2, 4)),
            ("street", HOUSE, (3, 3, 4)),
            ("cab", CAB, (2, 2, 3)),
        )
        for end, delay in zip(ends, gaps, strict=True)
    ]
    return tuple(sorted(events, key=lambda e: e[2]))


def trace():
    record = json.loads((HERE / "junction_take.json").read_bytes())
    if (
        record["map"] != "Brodek Vale"
        or record["fps"] != FPS
        or record["frames"] != COUNT
        or record["presentation_only"] is not True
    ):
        raise ValueError("Invalid staging clock")
    for row, key in zip(record["events"], beats(), strict=True):
        if (row["group"], row["departure"], row["contact"]) != key:
            raise ValueError(f"Timing changed at {key}")
        for name in ("from_m", "to_m"):
            if len(row[name]) != 3 or not all(map(isfinite, row[name])):
                raise ValueError(name)
        if row["from_m"] == row["to_m"]:
            raise ValueError("Coincident points")
    return record["events"]


def recoil(f):
    return sum(
        exp(-5.7 * ((f - t) / FPS)) * sin(16 * (f - t) / FPS)
        for _, t, _ in beats()
        if t <= f
    )
