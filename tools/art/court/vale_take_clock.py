"""The existing authored junction sequence, sampled from a single clock."""

from junction_clock import COUNT, FPS, HOUSE, STREET, ARMOUR, TRUCK, CAB, VIEWS, trace
from mobility import CONTACT

FALL = HOUSE[-1] + 12
IGNITION = TRUCK + 77
ROLES = ("intact", "bay", "open")


def state(f):
    if type(f) is not int or not 0 <= f < COUNT:
        raise ValueError("Outside the take")
    return ROLES[int(f >= HOUSE[-1]) + int(f >= FALL)]


def validate():
    hits = trace()
    if (
        tuple(row["contact"] for row in hits if row["group"] == "street") != HOUSE
        or ARMOUR[-1] != CONTACT
        or CAB[-1] >= IGNITION
        or FPS != 24
        or HOUSE[0] - STREET != 24
        or (COUNT, FALL) != (264, 116)
    ):
        raise ValueError("Changed junction clock")


def selection(height, frames, samples):
    validate()
    if (
        type(height) is not int
        or height not in VIEWS
        or type(samples) is not int
        or not 1 <= samples <= 64
    ):
        raise ValueError("Invalid camera or samples")
    for f in frames:
        state(f)
    if any(a >= b for a, b in zip(frames, frames[1:])):
        raise ValueError("Expected ascending frames")
    return frames or range(COUNT)
