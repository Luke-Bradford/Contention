"""Continuity checks for the private playback reference. No engine dependencies."""

from hashlib import sha256
import json
import math
from pathlib import Path

from bodywork_rules import HIT, FPS, validate
from exchange_timing import (
    COUNT,
    CONTACTS,
    DIVERGE,
    FIRST,
    FLIGHTS,
    TAKES,
    frame,
    release,
    path,
)

HERE = Path(__file__).resolve().parent


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def cue_sheet(timing, reference, take):
    """Validate order, transform handoff at release and final rest independently."""
    moving = take == "moving"
    if (
        take not in TAKES
        or timing["take"] != take
        or timing["first_frame"] != 0
        or timing["fps"] != FPS
        or not timing["presentation_only"]
        or len(timing["body"]) != COUNT
    ):
        raise ValueError("Wrong take or timeline")
    parts = timing["pieces"]
    if set(parts) != ({"arch", "mirror"} if moving else {"arch", "mirror", "door"}):
        raise ValueError("Wrong bodywork")
    for i, (p, hit, lag) in enumerate(
        zip(timing["cues"], CONTACTS, FLIGHTS, strict=True)
    ):
        if (
            p["departure"] != hit - lag - FIRST
            or p["contact"] != hit - FIRST
            or p["visible_on"] != ("road" if i == 2 and moving else "truck")
        ):
            raise ValueError("Mismatched source and contact")
    for i, row in enumerate(timing["body"]):
        x, y, z, *_ = path(frame(i), moving)
        if (
            not math.dist(row[:3], (y, -x, z)) < 0.00001
            or not abs(math.hypot(*row[3:]) - 1) < 0.00001
        ):
            raise ValueError("Truck trajectory")
    for name, track in parts.items():
        start = track["release"]
        if start != HIT[name] - FIRST or not start < track["land"] < COUNT:
            raise ValueError("Bad release or road sound")
        rows = track["poses"]
        if len(rows) != COUNT - start or rows[-1] != rows[-12]:
            raise ValueError("Short or drifting bodywork")
        src = reference[name]
        for index, row in enumerate(rows, start):
            f = frame(index)
            expected = src[min(len(src), f) - 1].copy()
            expected[1] -= release(f, HIT[name], moving)
            if len(row) != 7 or not math.dist(row, expected) < 0.00001:
                raise ValueError("Detached part no longer follows the baked world path")


def load_cues(root):
    cab = root.parent / "Bodywork" / "Cab"
    validate(cab)
    reference = json.loads((cab / "motion.json").read_bytes())["poses"]
    pins = json.loads((HERE / "exchange_takes.json").read_bytes())
    result = {}
    for take in TAKES:
        file = root / "Timing" / (take + ".json")
        if digest(file) != pins["timing"][take]:
            raise ValueError("Unapproved cue sheet " + take)
        result[take] = json.loads(file.read_bytes())
        cue_sheet(result[take], reference, take)
    a, b = result.values()
    if a["body"][:DIVERGE] != b["body"][:DIVERGE] or a["cues"][:2] != b["cues"][:2]:
        raise ValueError("Different approach")
    if not math.dist(a["body"][-1][:3], b["body"][-1][:3]) > 20:
        raise ValueError("Indistinguishable ending")
    return result
