"""Layout rules for the panel block that need no Blender, so they have unit tests (#491)."""
from __future__ import annotations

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
