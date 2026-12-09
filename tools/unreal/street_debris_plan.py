"""Where the look-dev street's debris lies (#557): heaps of broken concrete, brick, glass and litter along the kerbs, at
the feet of walls and under damaged facades, thicker near damage. Plain Python, no Unreal, so the rules have tests
(test_street_debris_plan.py); street_debris.py turns the plan into instanced meshes of the rubble kit (#574: heaps and
stock pieces; #583: a cone of rubble under each damaged facade bay, spill only at the toes of the larger heaps).

Everything is in metres on the street's own axes (x east, y north) with z up. Inputs:
  lines   (x0, y0, x1, y1, nx, ny, z, kind): a line the debris lies along, the unit normal of the side it lies on and
          the height of the ground there; kind is a key of KINDS.
  damage  (x, y, radius, weight): a place where something was hit. Debris is thicker within radius of it (weight 0..1:
          how much, at its centre, on top of the strip's own density).
  bays    (state, x, y, nx, ny): a damaged facade bay (a key of BAY_HEAPS): the foot of its wall at (x, y), the unit
          normal of the way it faces. bay_damage() turns bays into damage, bay_pieces() into the heaps under them.
The plan is deterministic: the same lines, damage and seed give the same list.
"""
import math
import random

# Per kind of line: how far from the line the debris reaches (min, max metres), the density it has with no damage
# near (0..1), pieces per metre of line at full density.
KINDS = {
    "kerb": {"reach": (0.2, 1.6), "base": 0.35, "per_m": 0.7},
    "gutter": {"reach": (0.1, 0.9), "base": 0.3, "per_m": 0.5},
    "wall": {"reach": (0.15, 1.5), "base": 0.45, "per_m": 0.8},
    "base": {"reach": (0.2, 2.6), "base": 0.5, "per_m": 0.9},
}
MAX_PIECES = 4000
PIECE_RATE = 3.0   # a multiplier on the kinds' per_m: the first pass (1.6) left the street bare from the RTS camera
PILE_FROM = 0.5   # a piece placed where the density is at least this is a heap (a cluster mesh), not a single chunk
# Heap sizes (#574), by the density where one lies: (name, smallest density, share of the heaps at or above that density
# that take this size), largest first; the last entry is the fallback. A large heap is 6 m across: only the hardest-hit
# ground has one.
HEAP_SIZES = (("large", 0.7, 0.40), ("medium", 0.5, 0.65), ("small", 0.0, 1.0))
HEAP_SCALE = (0.8, 1.25)
HEAP_RADIUS_M = {"small": 1.1, "medium": 1.9, "large": 3.0}   # about half the kit's heaps' long side
HEAP_GAP = 0.8      # two heaps' centres are at least this share of their radii apart
PILE_SHARE = 0.55   # of the pieces placed at or above PILE_FROM, the share that is a heap
PIECE_SCALE = (0.7, 1.5)   # a single piece of the kit's stock
# The flat spill (#583): only at the toes of the larger heaps, where a heap's dust and chips run out onto the ground. A
# heap gets SPILL_PER_HEAP of them by its size, each SPILL_AT of the heap's radius from its centre (the heap's own mesh
# covers the inside), turned along the heap's edge and scaled along and across by these ranges (the kit's rubble_spill is
# 3.51 x 1.98 m).
SPILL_PER_HEAP = {"medium": 1, "large": 2}
SPILL_AT = 0.9
SPILL_ALONG = (0.8, 1.1)
SPILL_ACROSS = (0.55, 0.85)
# A facade bay (the kit's facade_gutted / facade_collapsed, 10.8 m wide) is a place of ruin: the debris around it is
# denser (BAY_DAMAGE: radius in metres, weight), and a cone of rubble lies under it. BAY_HEAPS: per state, the heaps in
# front of the bay as (size, along the bay in bay widths from its centre, out from its wall in metres, scale). The
# mesh brings a heap of its own 1.4 m out from the wall: these start beyond it.
BAY_WIDTH_M = 10.8
BAY_DAMAGE = {"gutted": (9.0, 0.5), "collapsed": (13.0, 0.85)}
BAY_HEAPS = {
    "collapsed": (("large", 0.0, 3.6, 1.15), ("medium", -0.34, 3.0, 1.0), ("medium", 0.34, 2.8, 1.0),
                  ("medium", -0.1, 6.2, 0.9), ("small", 0.42, 5.2, 1.0)),
    "gutted": (("medium", -0.22, 2.4, 1.0), ("medium", 0.26, 2.2, 0.9), ("small", 0.0, 4.2, 1.0)),
}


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


def check_bays(bays):
    """The bays as checked tuples, or PlanError."""
    out = []
    for i, bay in enumerate(bays):
        if len(bay) != 5:
            raise PlanError(f"bay {i}: expected (state, x, y, nx, ny), got {bay!r}")
        _finite(bay[1:], f"bay {i}")
        if bay[0] not in BAY_HEAPS:
            raise PlanError(f"bay {i}: state {bay[0]!r} is not one of {sorted(BAY_HEAPS)}")
        if abs(math.hypot(bay[3], bay[4]) - 1.0) > 1e-6:
            raise PlanError(f"bay {i}: the normal ({bay[3]:g}, {bay[4]:g}) is not a unit vector")
        out.append(tuple(bay))
    return out


def bay_damage(bays):
    """The damage (x, y, radius, weight) the bays add: the debris near a bay is thicker, a collapsed one more so."""
    out = []
    for state, x, y, _nx, _ny in check_bays(bays):
        radius, weight = BAY_DAMAGE[state]
        out.append((x, y, radius, weight))
    return out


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


def bay_pieces(bays, z=0.0, seed=583):
    """The heaps under the bays, as pieces() entries (heap set, pile True): BAY_HEAPS of each bay's state, laid out in
    front of its wall on the side its normal points to, in the bay's own frame (along its wall, out from it)."""
    rng = random.Random(seed)
    out = []
    for state, x, y, nx, ny in check_bays(bays):
        ax, ay = -ny, nx   # along the wall: the normal turned a quarter
        for size, along, out_m, scale in BAY_HEAPS[state]:
            a = along * BAY_WIDTH_M + rng.uniform(-0.4, 0.4)
            o = out_m + rng.uniform(-0.3, 0.3)
            out.append({"x": x + ax * a + nx * o, "y": y + ay * a + ny * o, "z": z, "kind": "base",
                        "yaw_deg": rng.uniform(0.0, 360.0), "pitch_deg": rng.uniform(-6.0, 6.0),
                        "roll_deg": rng.uniform(-6.0, 6.0), "scale": scale * rng.uniform(0.95, 1.05),
                        "pile": True, "heap": size, "u": rng.random()})
    return out


def spills(pieces_list, seed=5832):
    """The spill at the toes of the larger heaps of pieces(): [{"x", "y", "z", "yaw_deg", "along", "across"}], SPILL_PER_HEAP
    of them to a heap by its size, on its edge and turned along it. Small heaps and single pieces have none."""
    rng = random.Random(seed)
    out = []
    for p in pieces_list:
        count = SPILL_PER_HEAP.get(p["heap"], 0)
        if not count:
            continue
        radius = HEAP_RADIUS_M[p["heap"]] * p["scale"] * SPILL_AT
        first = rng.uniform(0.0, 2.0 * math.pi)
        for n in range(count):
            angle = first + n * 2.0 * math.pi / count + rng.uniform(-0.5, 0.5)
            out.append({"x": p["x"] + math.cos(angle) * radius, "y": p["y"] + math.sin(angle) * radius, "z": p["z"],
                        "yaw_deg": math.degrees(angle) + 90.0 + (180.0 if rng.random() < 0.5 else 0.0),
                        "along": rng.uniform(*SPILL_ALONG), "across": rng.uniform(*SPILL_ACROSS)})
    return out


def pieces(lines, damage, seed=5571, fixed=()):
    """Scattered meshes: [{"x", "y", "z", "yaw_deg", "pitch_deg", "roll_deg", "scale", "pile", "heap", "kind", "u"}],
    where u is 0..1 (a pick of which mesh of the kind: the caller maps it) and heap is a pile's size ("small",
    "medium", "large": heap_size), None for a single piece. Dense near damage; heaps keep clear of each other. `fixed`
    is a list of pieces already decided (bay_pieces()): they come first in the result and their heaps are kept clear of
    too. Raises PlanError when there would be more than MAX_PIECES."""
    lines, damage = check(lines, damage)
    rng = random.Random(seed)
    out = list(fixed)
    heaps = [(p["x"], p["y"], HEAP_RADIUS_M[p["heap"]] * p["scale"]) for p in out if p["heap"] is not None]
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
