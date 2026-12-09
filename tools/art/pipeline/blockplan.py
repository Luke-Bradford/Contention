"""Layout rules for the panel block that need no Blender, so they have unit tests (#491)."""
from __future__ import annotations

import math

MAX_GONE = 0.95                   # share + bias of a surface that patches() may remove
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
    across rather than as scattered single cells. share = 0 gives no holes. share + bias is capped at
    MAX_GONE, so a bias can never strip a surface bare. The result is deterministic for a given rng state on
    one machine; sin and tanh may differ in the last bit between platforms, which can move a hole edge by a
    cell. That is fine here: this is art geometry, not simulation state (ADR-0003 does not apply)."""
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
        return share > 0.0 and field(u, v) < min(MAX_GONE, share + bias)
    return gone


MAX_SHEET_CELLS = 400_000   # a 250 m by 64 m wall at 0.2 m cells; more than that is a mistake in the caller


def solid_cells(nu: int, nv: int, keep) -> set:
    """The cells (i, j) of an nu by nv grid that `keep` wants, minus pinches.

    A pinch is two kept cells that touch only at a corner (the other two cells of that 2 by 2 block are
    missing). Left in, the skin would meet itself at a single vertex there (non-manifold). One cell of each
    pinch is dropped, repeatedly, until none is left."""
    if nu < 1 or nv < 1:
        raise ValueError("a sheet needs at least one cell each way")
    if nu * nv > MAX_SHEET_CELLS:
        raise ValueError(f"sheet of {nu} x {nv} cells is over the limit of {MAX_SHEET_CELLS}")
    cells = {(i, j) for i in range(nu) for j in range(nv) if keep(i, j)}
    changed = True
    while changed:
        changed = False
        for i, j in sorted(cells):
            for di in (1, -1):   # the diagonal neighbours above
                if (i + di, j + 1) in cells and (i + di, j) not in cells and (i, j + 1) not in cells:
                    cells.discard((i + di, j + 1))
                    changed = True
    return cells


def sheet_quads(cells: set) -> list:
    """Faces of the closed skin over `cells`, as quads of vertex keys (i, j, inner) with inner 0 on the outer
    face and 1 on the inner face: an outer and an inner quad per cell, and a side quad on every cell edge
    that has no neighbour."""
    quads = []
    for i, j in sorted(cells):
        quads.append(((i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0), (i, j + 1, 0)))
        quads.append(((i, j, 1), (i, j + 1, 1), (i + 1, j + 1, 1), (i + 1, j, 1)))
        for (di, dj), (a, b) in (((0, -1), ((i, j), (i + 1, j))), ((1, 0), ((i + 1, j), (i + 1, j + 1))),
                                 ((0, 1), ((i + 1, j + 1), (i, j + 1))), ((-1, 0), ((i, j + 1), (i, j)))):
            if (i + di, j + dj) not in cells:
                quads.append(((*a, 0), (*a, 1), (*b, 1), (*b, 0)))
    return quads
