"""Where the look-dev street's debris lies (#557): the strips of broken concrete, brick, glass and litter along the kerbs,
at the feet of walls and under damaged facades, thicker near damage. Plain Python, no Unreal, so the rules have tests
(test_street_debris_plan.py); street_debris.py turns the plan into instanced meshes of the rubble kit (#574: spill under each strip, heaps and stock
pieces on the pieces).

Everything is in metres on the street's own axes (x east, y north) with z up. Inputs:
  lines   (x0, y0, x1, y1, nx, ny, z, kind): a line the debris lies along, the unit normal of the side it lies on and
          the height of the ground there; kind is a key of KINDS.
  damage  (x, y, radius, weight): a place where something was hit. Debris is thicker within radius of it (weight 0..1:
          how much, at its centre, on top of the strip's own density).
The plan is deterministic: the same lines, damage and seed give the same list.
"""
import math
import random

# Per kind of line: how far from the line the debris reaches (min, max metres), the density it has with no damage
# near (0..1), pieces per metre of line at full density, and the decal strip's length (metres).
KINDS = {
    "kerb": {"reach": (0.2, 1.6), "base": 0.35, "per_m": 0.7, "strip_m": 3.4},
    "gutter": {"reach": (0.1, 0.9), "base": 0.3, "per_m": 0.5, "strip_m": 3.4},
    "wall": {"reach": (0.15, 1.5), "base": 0.45, "per_m": 0.8, "strip_m": 3.4},
    "base": {"reach": (0.2, 2.6), "base": 0.5, "per_m": 0.9, "strip_m": 3.4},
}
MAX_STRIPS = 600
MAX_PIECES = 4000
# Decal width across the strip (metres) at density 0 and 1; the opacity share the strip is drawn with.
STRIP_WIDTH = (0.9, 3.0)
GAP_SHARE = 0.55   # a strip where the density is 0 is left out with this chance: the line is broken, not continuous
PIECE_RATE = 3.0   # a multiplier on the kinds' per_m: the first pass (1.6) left the street bare from the RTS camera
PILE_FROM = 0.6   # a piece placed where the density is at least this is a heap (a cluster mesh), not a single chunk
# Heap sizes (#574), by the density where one lies: (name, smallest density, share of the heaps at or above that density
# that take this size), largest first; the last entry is the fallback. A large heap is 6 m across: only the hardest-hit
# ground has one.
HEAP_SIZES = (("large", 0.75, 0.30), ("medium", 0.55, 0.60), ("small", 0.0, 1.0))
HEAP_SCALE = (0.8, 1.25)
HEAP_RADIUS_M = {"small": 1.1, "medium": 1.9, "large": 3.0}   # about half the kit's heaps' long side
HEAP_GAP = 0.8      # two heaps' centres are at least this share of their radii apart
PILE_SHARE = 0.4   # of the pieces placed at or above PILE_FROM, the share that is a heap
PIECE_SCALE = (0.7, 1.5)   # a single piece of the kit's stock
# The flat spill laid under each strip (the kit's rubble_spill is 3.51 x 1.98 m): its scale along and across the strip.
SPILL_SIZE_M = (3.51, 1.98)
SPILL_ALONG = (0.85, 1.3)
SPILL_ACROSS = (0.6, 1.5)


class PlanError(ValueError):
    """The lines or damage handed to this module are not usable."""


def _finite(values, what):
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
        raise PlanError(f"{what}: {values!r} has a value that is not a finite number")


def check(lines, damage):
    """The lines and damage as checked tuples, or PlanError."""
    out_lines, out_damage = [], []
    for i, line in enumerate(lines):
        if len(line) != 8:
            raise PlanError(f"line {i}: expected (x0, y0, x1, y1, nx, ny, z, kind), got {line!r}")
        _finite(line[:7], f"line {i}")
        if line[7] not in KINDS:
            raise PlanError(f"line {i}: kind {line[7]!r} is not one of {sorted(KINDS)}")
        if (line[0], line[1]) == (line[2], line[3]):
            raise PlanError(f"line {i}: both ends are at ({line[0]:g}, {line[1]:g})")
        if abs(math.hypot(line[4], line[5]) - 1.0) > 1e-6:
            raise PlanError(f"line {i}: the normal ({line[4]:g}, {line[5]:g}) is not a unit vector")
        out_lines.append(tuple(line))
    for i, d in enumerate(damage):
        if len(d) != 4:
            raise PlanError(f"damage {i}: expected (x, y, radius, weight), got {d!r}")
        _finite(d, f"damage {i}")
        if d[2] <= 0.0 or not 0.0 <= d[3] <= 1.0:
            raise PlanError(f"damage {i}: radius must be above 0 and weight within 0..1, got {d!r}")
        out_damage.append(tuple(d))
    return out_lines, out_damage


def density(x, y, base, damage):
    """0..1: the strip's own density plus what the damage near (x, y) adds (smooth, none past each radius)."""
    d = base
    for dx, dy, radius, weight in damage:
        t = max(0.0, 1.0 - math.hypot(x - dx, y - dy) / radius)
        d += weight * t * t * (3.0 - 2.0 * t)
    return min(1.0, d)


def heap_size(d, roll):
    """The heap size ("small", "medium" or "large") for a heap at density d (0..1) and a dice roll in 0..1."""
    for name, from_density, share in HEAP_SIZES:
        if d >= from_density and roll < share:
            return name
    return HEAP_SIZES[-1][0]


def spill_scale(strip):
    """(along, across): the scale of the kit's spill mesh laid on a strip of strips(), so it covers the strip's length
    and width within a range that keeps it a spill and not a stretched sheet."""
    along = min(SPILL_ALONG[1], max(SPILL_ALONG[0], strip["length"] / SPILL_SIZE_M[0]))
    across = min(SPILL_ACROSS[1], max(SPILL_ACROSS[0], strip["width"] / SPILL_SIZE_M[1]))
    return along, across


def strips(lines, damage, seed=557):
    """Strips of spill: [{"x", "y", "yaw_deg", "length", "width", "z", "density"}], centred on each line's debris side,
    their long axis along the line. Raises PlanError when there would be more than MAX_STRIPS."""
    lines, damage = check(lines, damage)
    rng = random.Random(seed)
    out = []
    for x0, y0, x1, y1, nx, ny, z, kind in lines:
        k = KINDS[kind]
        length = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        count = max(1, int(round(length / k["strip_m"])))
        for n in range(count):
            t = (n + 0.5 + rng.uniform(-0.2, 0.2)) / count
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            d = density(px, py, k["base"], damage)
            if rng.random() < (1.0 - d) * GAP_SHARE:
                continue
            width = STRIP_WIDTH[0] + (STRIP_WIDTH[1] - STRIP_WIDTH[0]) * d
            out_by = k["reach"][0] + (width * 0.5 - 0.2) * rng.uniform(0.7, 1.0)
            out.append({"x": px + nx * out_by, "y": py + ny * out_by,
                        "yaw_deg": math.degrees(math.atan2(uy, ux)) + (180.0 if rng.random() < 0.5 else 0.0),
                        "length": k["strip_m"] * rng.uniform(0.95, 1.25), "width": width, "z": z, "density": d,
                        "across": (nx, ny)})
    if len(out) > MAX_STRIPS:
        raise PlanError(f"{len(out)} spill strips: at most {MAX_STRIPS}")
    return out


def pieces(lines, damage, seed=5571):
    """Scattered meshes: [{"x", "y", "z", "yaw_deg", "pitch_deg", "roll_deg", "scale", "pile", "heap", "kind", "u"}],
    where u is 0..1 (a pick of which mesh of the kind: the caller maps it) and heap is a pile's size ("small",
    "medium", "large": heap_size), None for a single piece. Dense near damage; heaps keep clear of each other.
    Raises PlanError when there would be more than MAX_PIECES."""
    lines, damage = check(lines, damage)
    rng = random.Random(seed)
    out = []
    heaps = []   # (x, y, radius) of the heaps placed so far
    for x0, y0, x1, y1, nx, ny, z, kind in lines:
        k = KINDS[kind]
        length = math.hypot(x1 - x0, y1 - y0)
        steps = int(length / 0.5)
        for n in range(steps):
            t = (n + rng.random()) * 0.5 / length
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            d = density(px, py, k["base"], damage)
            # A chance per 0.5 m of line: per_m * 0.5 * PIECE_RATE at density 1 (capped at 1), falling with the square
            # of the density: sparse far from damage.
            if rng.random() >= min(1.0, k["per_m"] * 0.5 * PIECE_RATE * d * d):
                continue
            reach = k["reach"][0] + (k["reach"][1] - k["reach"][0]) * rng.random() ** 1.5
            pile = d >= PILE_FROM and rng.random() < PILE_SHARE
            heap = heap_size(d, rng.random()) if pile else None
            piece_scale = rng.uniform(*PIECE_SCALE)   # drawn always: a rejected heap must not shift the stream
            scale = rng.uniform(*HEAP_SCALE) if pile else piece_scale
            x, y = px + nx * reach, py + ny * reach
            if heap is not None:
                # A heap is metres across: one that would sit on another becomes a single piece.
                radius = HEAP_RADIUS_M[heap] * scale
                if any(math.hypot(x - hx, y - hy) < (radius + hr) * HEAP_GAP for hx, hy, hr in heaps):
                    pile, heap, scale = False, None, piece_scale
                else:
                    heaps.append((x, y, radius))
            out.append({"x": x, "y": y, "z": z, "kind": kind,
                        "yaw_deg": rng.uniform(0.0, 360.0), "pitch_deg": rng.uniform(-8.0, 8.0),
                        "roll_deg": rng.uniform(-8.0, 8.0), "scale": scale,
                        "pile": pile, "heap": heap, "u": rng.random()})
    if len(out) > MAX_PIECES:
        raise PlanError(f"{len(out)} pieces: at most {MAX_PIECES}")
    return out
