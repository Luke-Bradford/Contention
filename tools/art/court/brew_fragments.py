"""Small rotating fragments for a fixed camera study, in local metres."""

from dataclasses import dataclass
from math import cos, sin, expm1, tau
from random import Random

from brew_track import bed


@dataclass(frozen=True)
class Fragment:
    x: float
    y: float
    vz: float
    length: float
    release: float
    yaw: float
    spin: float
    landing: float

    def position(self, t):
        # Linear drag. Keep a little momentum when the piece hits the verge.
        dt = min(max(t, 0.0), self.landing)
        flight = -expm1(-1.13 * dt) / 1.13
        rest = max(0.0, t - self.landing)
        distance = flight - 0.045 * expm1(-rest * 8.0)
        x = -0.34 + self.x * distance
        y = 0.096 + self.y * distance
        floor = bed(x, y) + 0.017
        if rest:
            return x, y, floor + 0.085 * sin(min(rest / 0.23, 1.0) * tau * 0.5)
        z = 2.32 + self.vz * flight + (flight - dt) * 9.81 / 1.13
        return x, y, max(floor, z)


def pieces(seed):
    rng = Random(seed)
    result = []
    # Bias the spread to the two sides. Skip landings within the track envelope.
    for _ in range(98):
        yaw = rng.uniform(-1.15, 1.15) + rng.choice((1, -1)) * 1.51
        speed = rng.uniform(5.0, 16.0)
        length = 0.044 + 0.28 * rng.random() ** 3
        delay = rng.uniform(0.0, 0.133)
        spin = rng.uniform(-30.0, 30.0)
        args = (speed * cos(yaw), speed * sin(yaw), rng.uniform(1.4, 9.2), length, delay, yaw, spin)
        shard = Fragment(*args, 4.0)
        lo, hi = 0.0, 4.0
        for _ in range(14):
            t = (lo + hi) * 0.5
            x, y, z = shard.position(t)
            if z <= bed(x, y) + 0.017:
                hi = t
            else:
                lo = t
        x, y, z = shard.position(hi)
        if abs(y + 0.28 * x) > 2.6:
            result.append(Fragment(*args, hi))
    return result


# Centred FBX of the detached turret. Anchor above its measured ring
# (the barrel shifts the bounds centre 1.836 m away from the ring).
PIVOT = (0.015, -1.8360108, -0.15)
FLIGHT = 2.264


def throw(t):
    """Mass point and UE yaw/pitch/roll. Private track, fixed first contact."""
    if t < 0:
        raise ValueError("Negative flight age")
    if t < FLIGHT:
        f = t / FLIGHT
        z = 2.38950453 * (1.0 - f) + 0.738 * f + 4.9 * t * (FLIGHT - t)
        return (-0.33644159 - 9.35355841 * f, 0.09647269 - 2.62647269 * f, z), (
            94.0 + 307.0 * f,
            13.0 * sin(tau * f) - 4.0 * f,
            -16.0 * sin(0.5 * tau * f) - 6.0 * f,
        )
    # Contact was sampled from the skirt and gun against the relief. The
    # first strike is on the low rim. Bleed off spin during the short skid.
    r = min(1.0, (t - FLIGHT) / 0.285)
    q = r * (2.0 - r)
    z = 0.738 - 0.114 * q + 0.093 * 4 * r * (1.0 - r)
    return (-9.69 - 0.43 * q, -2.53 - 0.11 * q, z), (401.0 + 11.0 * q, -4.0 + 4.0 * q, -6.0 + 6.0 * q)
