"""Where the look-dev street's scattered clutter lies (#606, the 16-piece clutter kit of art round 11, D:/Contention/work/assets-r11): sofas,
mattresses, boards, tyres, bricks, film and the rest, on the yards, the pavements by the kerb and the road. Plain Python, no
Unreal, so the rules have tests (test_street_clutter_plan.py); street_fought.py turns the plan into instanced meshes.

Everything is in metres on the street's own axes (x east, y north), yaw anticlockwise from east, like street_fought_plan.py.

The densities are the kit's scatter_profiles.json: pieces per 100 m^2 of each surface, by piece. They are the density at the
hardest-hit ground. The damage list (the same the debris and the craters use) thins them elsewhere: a piece is kept with
probability FLOOR where nothing was hit, rising to 1 where the debris's own density is FULL_AT or more. So the street's
fought-over places carry the report's counts and the quiet ground has a fifth of them. The cost is bounded the same way:
every placed piece is a hierarchical instance that fades out by distance, but a yard at the full 26 to 100 m^2 would be
eight thousand pieces.

A zone is (kind, (x0, y0, x1, y1), z): kind "yard", "kerb" or "road". The plan is deterministic: the same zones, keep-outs, damage
and seed give the same list. Every candidate draws the same random numbers whether it is kept or not, so rejecting one moves no
other piece.
"""
import math
import random

import street_debris_plan

# Pieces per 100 m^2 by surface (the kit's scatter_profiles.json; yard 26, kerb 18, road 8).
COUNTS = {
    "yard": {"clutter_sofa": 1, "clutter_mattress": 1, "clutter_chair": 1, "clutter_door": 1, "clutter_sash": 1,
             "clutter_roofing": 1, "clutter_timber": 2, "clutter_tyre": 2, "clutter_basin": 1, "clutter_brick_spill": 4,
             "clutter_branch": 2, "clutter_crushed_carton": 2, "clutter_card_sheet": 2, "clutter_split_crate": 1,
             "clutter_plastic_bag": 3, "clutter_gutter": 1},
    "kerb": {"clutter_sash": 1, "clutter_roofing": 1, "clutter_timber": 1, "clutter_tyre": 2, "clutter_brick_spill": 4,
             "clutter_branch": 2, "clutter_crushed_carton": 1, "clutter_card_sheet": 2, "clutter_split_crate": 1,
             "clutter_plastic_bag": 2, "clutter_gutter": 1},
    "road": {"clutter_roofing": 1, "clutter_timber": 1, "clutter_tyre": 1, "clutter_brick_spill": 1, "clutter_branch": 1,
             "clutter_card_sheet": 1, "clutter_plastic_bag": 1, "clutter_gutter": 1},
}
PER_100_M2 = {"yard": 26, "kerb": 18, "road": 8}
IDS = tuple(sorted({i for counts in COUNTS.values() for i in counts}))
SCALE = (0.8, 1.2)
TILT_DEG = 4.0              # flat pieces lie close to the ground: a few degrees of roll and pitch
KERB_ALIGN_DEG = 25.0       # kerb pieces lie within this of the kerb's line (long ones parallel to it)
FLOOR = 0.2                 # the share kept where nothing was hit
FULL_AT = 0.45              # the debris density (street_debris_plan.density, base 0) at which all are kept
MAX_PIECES = 6000
MAX_CANDIDATES = 200000     # candidates drawn before any is kept: a zone too large for this stops the plan at once
KERB_STREET_YAW_DEG = 90.0  # the street runs north


class PlanError(ValueError):
    """The zones, keep-outs or damage handed to this module are not usable."""


def _finite(values, what):
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
        raise PlanError(f"{what}: {values!r} has a value that is not a finite number")


def check(zones, keep_out, damage, avoid):
    """The inputs as checked tuples, or PlanError."""
    out = []
    for i, zone in enumerate(zones):
        if len(zone) != 3 or zone[0] not in COUNTS or len(zone[1]) != 4:
            raise PlanError(f"zone {i}: expected (kind, (x0, y0, x1, y1), z) with kind one of {sorted(COUNTS)}, got {zone!r}")
        _finite([*zone[1], zone[2]], f"zone {i}")
        x0, y0, x1, y1 = zone[1]
        if x1 <= x0 or y1 <= y0:
            raise PlanError(f"zone {i}: {zone[1]!r} is empty")
        out.append((zone[0], tuple(zone[1]), float(zone[2])))
    for rect in keep_out:
        _finite(rect, "keep-out")
        if len(rect) != 4 or rect[2] < rect[0] or rect[3] < rect[1]:
            raise PlanError(f"keep-out {rect!r} is not (x0, y0, x1, y1)")
    for d in damage:
        _finite(d, "damage")
        if len(d) != 4 or d[2] <= 0.0:
            raise PlanError(f"damage {d!r} is not (x, y, radius > 0, weight)")
    for a in avoid:
        _finite(a, "avoid")
        if len(a) != 3 or a[2] < 0.0:
            raise PlanError(f"avoid {a!r} is not (x, y, radius >= 0)")
    return out, [tuple(k) for k in keep_out], [tuple(d) for d in damage], [tuple(a) for a in avoid]


def keep_share(x, y, damage):
    """0..1: how likely a piece at (x, y) is kept: FLOOR with nothing hit, 1 from FULL_AT up."""
    d = street_debris_plan.density(x, y, 0.0, damage)
    return FLOOR + (1.0 - FLOOR) * min(1.0, d / FULL_AT)


def counts_for(kind, area_m2):
    """{id: candidates} for a zone of area_m2: the kit's count per 100 m^2 times the area, rounded."""
    return {i: round(n * area_m2 / 100.0) for i, n in COUNTS[kind].items()}


def plan(zones, keep_out, damage, avoid=(), seed=6061):
    """[{"id", "kind", "x", "y", "z", "yaw_deg", "scale", "tilt_deg", "pitch_deg"}]. Candidates are counts_for each zone, in zone
    order and sorted id order; one is kept when its draw is under keep_share there and it is clear of every keep-out rectangle
    and every `avoid` circle (x, y, radius). PlanError when an input is not usable or more than MAX_PIECES are kept."""
    zones, keep_out, damage, avoid = check(zones, keep_out, damage, avoid)
    candidates = sum(sum(counts_for(kind, (x1 - x0) * (y1 - y0)).values()) for kind, (x0, y0, x1, y1), _z in zones)
    if candidates > MAX_CANDIDATES:
        raise PlanError(f"{candidates} candidates: at most {MAX_CANDIDATES}")
    rng = random.Random(seed)
    out = []
    for kind, (x0, y0, x1, y1), z in zones:
        for piece, n in sorted(counts_for(kind, (x1 - x0) * (y1 - y0)).items()):
            for _ in range(n):
                x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
                keep, yaw, flip = rng.random(), rng.uniform(0.0, 360.0), rng.random()
                scale, roll, pitch, along = rng.uniform(*SCALE), rng.uniform(-TILT_DEG, TILT_DEG), \
                    rng.uniform(-TILT_DEG, TILT_DEG), rng.uniform(-KERB_ALIGN_DEG, KERB_ALIGN_DEG)
                if kind == "kerb":
                    yaw = KERB_STREET_YAW_DEG + along + (180.0 if flip < 0.5 else 0.0)
                if keep >= keep_share(x, y, damage):
                    continue
                if any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in keep_out):
                    continue
                if any(math.hypot(x - ax, y - ay) < ar for ax, ay, ar in avoid):
                    continue
                out.append({"id": piece, "kind": kind, "x": x, "y": y, "z": z, "yaw_deg": yaw, "scale": scale,
                            "tilt_deg": roll, "pitch_deg": pitch})
    if len(out) > MAX_PIECES:
        raise PlanError(f"{len(out)} pieces: at most {MAX_PIECES}")
    return out
