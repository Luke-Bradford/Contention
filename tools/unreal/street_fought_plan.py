"""Where the look-dev street's fought-over ground lies (#590, kit of round 8): shell craters in the yards and on the road, the
household clutter blown out of the flats, and tyre ruts across the yards. Plain Python, no Unreal, so the rules have tests
(test_street_fought_plan.py); street_fought.py turns the plan into instanced meshes.

Everything is in metres on the street's own axes (x east, y north). Damage drives density: the same (x, y, radius, weight)
list as the kerb debris (street_debris_plan.density), so craters, clutter and heaps thicken in the same places.
The plan is deterministic: the same inputs and seed give the same lists.

Inputs:
  yards   (x0, y0, x1, y1) open ground the soil craters, clutter and ruts may lie on.
  keep_out (x0, y0, x1, y1) ground they may not: the roads and pavements, the side street, the buildings' footprints.
  damage  (x, y, radius, weight) as street_debris_plan.
  roads   (x, y, asset id) the asphalt craters, chosen by hand where the road is open (the barriers and the wreck's
          lanes are not): the caller owns the layout, this module owns only the rules for the rest.
"""
import math
import random

import street_debris_plan

SOIL_CRATERS = ("crater_soil_150", "crater_soil_300", "crater_soil_600")
# Half the mesh's longer side (manifest size_m: 2.4, 4.5 and 9.1 m): two craters' centres keep these apart, summed.
CRATER_RADIUS_M = {"crater_soil_150": 1.3, "crater_soil_300": 2.3, "crater_soil_600": 4.6,
                   "crater_asphalt_180": 1.4, "crater_asphalt_360": 2.7}
# Soil crater size by the damage density where it lies, largest first (density from, share of the craters at or above it).
CRATER_SIZES = (("crater_soil_600", 0.3, 0.5), ("crater_soil_300", 0.12, 0.6), ("crater_soil_150", 0.0, 1.0))
CRATER_TRIES = 4000
CRATER_COUNT = 18
CRATER_BASE = 0.05      # the yards' own density where nothing was hit: a few stray rounds
CRATER_GAIN = 4.0       # a try is accepted with probability CRATER_GAIN * density squared: full at 0.5
CRATER_FROM = 0.15      # no crater where the density is lower than this (no round fell far from the fight)
CRATER_GAP = 1.1        # two craters' centres are at least this share of their radii apart
CRATER_SCALE = (0.9, 1.3)

PROPS = ("yard_sofa", "yard_mattress", "yard_door", "yard_sash", "yard_roofing", "yard_timber", "yard_tyre", "yard_swing",
         "yard_climber", "yard_chair", "yard_cabinet", "yard_basin")
# The bent playground frames are two of the twelve and are set pieces: picked less often than the rest.
PROP_WEIGHT = {"yard_swing": 0.4, "yard_climber": 0.4}
PROP_TRIES = 9000
PROP_COUNT = 140
PROP_BASE = 0.03
PROP_GAIN = 5.0         # a try is accepted with probability PROP_GAIN * density squared: full at 0.45, a few in a hundred at 0.07
PROP_SCALE = (0.85, 1.15)
PROP_GAP_M = 1.4        # props do not stand on one another

CLUSTERS = ("yard_cluster_dwellings", "yard_cluster_scrap", "yard_cluster_play")
CLUSTER_COUNT = {"yard_cluster_dwellings": 4, "yard_cluster_scrap": 4, "yard_cluster_play": 1}
CLUSTER_FROM = {"yard_cluster_dwellings": 0.3, "yard_cluster_scrap": 0.15, "yard_cluster_play": 0.0}
# The playground cluster stands where the yard is least hit (a playground is where people lived, not where the shells fell).
CLUSTER_UNTIL = {"yard_cluster_play": 0.12}
CLUSTER_GAP_M = 12.0
CLUSTER_TRIES = 20000

RUTS = ("mud_ruts_straight", "mud_ruts_bend", "mud_ruts_crossed")
RUT_COUNT = 9
RUT_TRIES = 3000
RUT_BASE = 0.1
RUT_GAP_M = 14.0
RUT_YAW_SPREAD_DEG = 25.0   # the strips lead across the yards towards the road, within this of east-west
RUT_RADIUS_M = 6.0          # the strip's half length: all of it must lie in the yards

MAX_PIECES = 600


class FoughtError(ValueError):
    """The yards, keep-out rectangles, damage or road craters handed to this module are not usable."""


def _finite(values, what):
    try:
        street_debris_plan._finite(values, what)
    except street_debris_plan.PlanError as error:
        raise FoughtError(str(error))


def _rect_check(rects, what):
    out = []
    for i, r in enumerate(rects):
        _finite(r, f"{what} {i}")
        if len(r) != 4 or r[0] >= r[2] or r[1] >= r[3]:
            raise FoughtError(f"{what} {i}: expected (x0, y0, x1, y1) with x0 < x1 and y0 < y1, got {r!r}")
        out.append(tuple(r))
    return out


def _inside(x, y, rects, margin=0.0):
    return any(x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin for x0, y0, x1, y1 in rects)


def check(yards, keep_out, damage, roads):
    """The inputs as checked tuples, or FoughtError."""
    yards = _rect_check(yards, "yard")
    keep_out = _rect_check(keep_out, "keep-out")
    try:
        _lines, damage = street_debris_plan.check([], damage)
    except street_debris_plan.PlanError as error:
        raise FoughtError(str(error))
    for i, road in enumerate(roads):
        if len(road) != 3 or road[2] not in CRATER_RADIUS_M or not road[2].startswith("crater_asphalt"):
            raise FoughtError(f"road crater {i}: expected (x, y, an asphalt crater id), got {road!r}")
        _finite(road[:2], f"road crater {i}")
    if not yards:
        raise FoughtError("no yards")
    return yards, keep_out, damage, [tuple(r) for r in roads]


def _pick(rng, yards):
    """A uniform point in the yards (weighted by area)."""
    areas = [(x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in yards]
    x0, y0, x1, y1 = rng.choices(yards, weights=areas)[0]
    return rng.uniform(x0, x1), rng.uniform(y0, y1)


def _within_yard(x, y, radius, yards):
    """True when the whole circle of this radius round (x, y) lies inside one yard."""
    return any(x0 + radius <= x <= x1 - radius and y0 + radius <= y <= y1 - radius for x0, y0, x1, y1 in yards)


def crater_size(d, roll):
    """The soil crater id for a crater at density d (0..1) and a dice roll in 0..1."""
    for name, from_density, share in CRATER_SIZES:
        if d >= from_density and roll < share:
            return name
    return CRATER_SIZES[-1][0]


def craters(yards, keep_out, damage, roads=(), seed=5901):
    """[{"id", "x", "y", "yaw_deg", "scale", "surface"}]: the road's craters as given, then the soil craters, most damaged
    ground first in effect (a try is accepted by the density where it falls, and a crater keeps clear of every other)."""
    yards, keep_out, damage, roads = check(yards, keep_out, damage, roads)
    rng = random.Random(seed)
    out = [{"id": a, "x": x, "y": y, "yaw_deg": rng.uniform(0.0, 360.0), "scale": 1.0, "surface": "asphalt"}
           for x, y, a in roads]
    placed = [(c["x"], c["y"], CRATER_RADIUS_M[c["id"]]) for c in out]
    soil = 0
    for _ in range(CRATER_TRIES):
        if soil == CRATER_COUNT:
            break
        x, y = _pick(rng, yards)
        d = street_debris_plan.density(x, y, CRATER_BASE, damage)
        roll, accept, yaw, scale = rng.random(), rng.random(), rng.uniform(0.0, 360.0), rng.uniform(*CRATER_SCALE)
        if d < CRATER_FROM or accept >= CRATER_GAIN * d * d:
            continue
        name = crater_size(d, roll)
        radius = CRATER_RADIUS_M[name] * scale
        if not _within_yard(x, y, radius, yards) or _inside(x, y, keep_out, radius * 0.6) or any(
                math.hypot(x - px, y - py) < (radius + pr) * CRATER_GAP for px, py, pr in placed):
            continue
        placed.append((x, y, radius))
        out.append({"id": name, "x": x, "y": y, "yaw_deg": yaw, "scale": scale, "surface": "soil"})
        soil += 1
    return out


def props(yards, keep_out, damage, avoid=(), seed=5902):
    """[{"id", "x", "y", "yaw_deg", "scale", "tilt_deg"}]: single pieces of household clutter, thick where the damage is.
    `avoid` is a list of (x, y, radius) already taken (craters, clusters): a prop does not lie inside one."""
    yards, keep_out, damage, _roads = check(yards, keep_out, damage, ())
    rng = random.Random(seed)
    weights = [PROP_WEIGHT.get(p, 1.0) for p in PROPS]
    taken = list(avoid)
    out = []
    for _ in range(PROP_TRIES):
        if len(out) == PROP_COUNT:
            break
        x, y = _pick(rng, yards)
        d = street_debris_plan.density(x, y, PROP_BASE, damage)
        accept, name = rng.random(), rng.choices(PROPS, weights=weights)[0]
        yaw, scale, tilt = rng.uniform(0.0, 360.0), rng.uniform(*PROP_SCALE), rng.uniform(-5.0, 5.0)
        if accept >= PROP_GAIN * d * d or _inside(x, y, keep_out, 0.3):
            continue
        if any(math.hypot(x - px, y - py) < pr + PROP_GAP_M * 0.5 for px, py, pr in taken):
            continue
        taken.append((x, y, 0.0))
        out.append({"id": name, "x": x, "y": y, "yaw_deg": yaw, "scale": scale, "tilt_deg": tilt})
    return out


def clusters(yards, keep_out, damage, avoid=(), seed=5903):
    """[{"id", "x", "y", "yaw_deg", "scale"}]: the assembled clusters, each kind CLUSTER_COUNT times, apart from one another
    by CLUSTER_GAP_M, on ground whose density is within CLUSTER_FROM..CLUSTER_UNTIL of its kind. `avoid` as props()."""
    yards, keep_out, damage, _roads = check(yards, keep_out, damage, ())
    rng = random.Random(seed)
    taken = list(avoid)
    out = []
    for name in CLUSTERS:
        got = 0
        for _ in range(CLUSTER_TRIES):
            if got == CLUSTER_COUNT[name]:
                break
            x, y = _pick(rng, yards)
            yaw = rng.uniform(0.0, 360.0)
            d = street_debris_plan.density(x, y, PROP_BASE, damage)
            if d < CLUSTER_FROM[name] or d > CLUSTER_UNTIL.get(name, 1.0) or _inside(x, y, keep_out, 1.5):
                continue
            if any(math.hypot(x - px, y - py) < pr + CLUSTER_GAP_M * 0.5 for px, py, pr in taken):
                continue
            taken.append((x, y, 1.5))
            out.append({"id": name, "x": x, "y": y, "yaw_deg": yaw, "scale": 1.0})
            got += 1
    return out


def ruts(yards, keep_out, damage, avoid=(), seed=5904):
    """[{"id", "x", "y", "yaw_deg", "scale"}]: tyre-rut strips across the yards, running within RUT_YAW_SPREAD_DEG of east-west
    (towards the road), apart from one another by RUT_GAP_M. Heavier where the damage is: vehicles came for it."""
    yards, keep_out, damage, _roads = check(yards, keep_out, damage, ())
    rng = random.Random(seed)
    taken = list(avoid)
    out = []
    for _ in range(RUT_TRIES):
        if len(out) == RUT_COUNT:
            break
        x, y = _pick(rng, yards)
        d = street_debris_plan.density(x, y, RUT_BASE, damage)
        accept, name = rng.random(), rng.choice(RUTS)
        yaw = rng.choice((0.0, 180.0)) + rng.uniform(-RUT_YAW_SPREAD_DEG, RUT_YAW_SPREAD_DEG)
        if accept >= d * 1.6:
            continue
        # The strip's own ends, not only its centre, must be on open ground.
        ends = [(x + math.cos(math.radians(yaw)) * s * RUT_RADIUS_M, y + math.sin(math.radians(yaw)) * s * RUT_RADIUS_M)
                for s in (-1.0, 0.0, 1.0)]
        if any(_inside(ex, ey, keep_out, 0.5) or not _inside(ex, ey, yards) for ex, ey in ends):
            continue
        if any(math.hypot(x - px, y - py) < pr + RUT_GAP_M * 0.5 for px, py, pr in taken):
            continue
        taken.append((x, y, RUT_RADIUS_M))
        out.append({"id": name, "x": x, "y": y, "yaw_deg": yaw, "scale": 1.0})
    return out


def plan(yards, keep_out, damage, roads=(), seed=0):
    """The whole fought-over ground: {"craters", "clusters", "props", "ruts"}, each a list of dicts with the keys above.
    Craters first, then clusters, then props and ruts keep clear of them. seed shifts every stream (0: the default seeds)."""
    c = craters(yards, keep_out, damage, roads, seed=5901 + seed)
    taken = [(p["x"], p["y"], CRATER_RADIUS_M[p["id"]] * p["scale"]) for p in c]
    cl = clusters(yards, keep_out, damage, taken, seed=5903 + seed)
    taken += [(p["x"], p["y"], 1.5) for p in cl]
    pr = props(yards, keep_out, damage, taken, seed=5902 + seed)
    ru = ruts(yards, keep_out, damage, taken, seed=5904 + seed)
    total = len(c) + len(cl) + len(pr) + len(ru)
    if total > MAX_PIECES:
        raise FoughtError(f"{total} pieces: at most {MAX_PIECES}")
    return {"craters": c, "clusters": cl, "props": pr, "ruts": ru}
