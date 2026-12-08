"""Layout rules for the panel block that need no Blender, so they have unit tests (#491)."""
from __future__ import annotations

import math

STEP = (0.22, 0.45, 0.72, 0.88)   # share of the storeys left standing, from the corner bay inwards


def collapse_profile(bays: int, storeys: int, collapse: int, rng) -> list:
    """Storeys left standing at the front of each bay. The last `collapse` bays step down to the +X corner.

    Rules: untouched bays keep every storey; a collapsed bay keeps at least one and loses at least one; the
    first bay never collapses (something must hold the roof slab)."""
    if bays < 1 or storeys < 1 or collapse < 0:
        raise ValueError("bays and storeys must be at least 1, collapse at least 0")
    keep = [storeys] * bays
    if storeys < 2:
        return keep
    for j in range(min(collapse, bays - 1)):   # j = 0 is the corner bay
        fraction = STEP[min(j, len(STEP) - 1)]
        keep[bays - 1 - j] = max(1, min(storeys - 1, round(storeys * fraction + rng.uniform(-0.6, 0.6))))
    return keep


def patches(rng, share: float):
    """Returns gone(u, v, bias=0) -> bool: a smooth field of holes covering about `share` of a surface
    (fallen plaster, missing roof tiles). `bias` raises the chance locally (near the ground, at a ridge).

    The field is a sum of sine waves with random phases, so holes come in ragged patches a metre or two
    across rather than as scattered single cells. share = 0 gives no holes; the result is deterministic for
    a given rng state."""
    if not 0.0 <= share <= 0.9:
        raise ValueError("share must be between 0 and 0.9")
    waves = []
    for _ in range(10):   # random directions as well as lengths, or the holes line up in diagonal bands
        f, ang = rng.uniform(0.45, 2.0), rng.uniform(0.0, 2 * math.pi)
        waves.append((f * math.cos(ang), f * math.sin(ang), rng.uniform(0.0, 2 * math.pi)))

    def field(u, v):   # roughly uniform on 0..1
        s = sum(math.sin(u * fu + v * fv + ph) for fu, fv, ph in waves) / len(waves)
        return 0.5 + 0.5 * math.tanh(3.0 * s)

    def gone(u, v, bias=0.0):
        return share > 0.0 and field(u, v) < share + bias
    return gone
