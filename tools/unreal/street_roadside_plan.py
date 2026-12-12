"""Where the look-dev street's cars and utility poles stand (#543 car family, #542 poles and cables; kit of art round 9,
D:/Contention/work/assets-r9). Plain Python, no Unreal, so the rules have tests (test_street_roadside_plan.py); street_roadside.py turns
the plan into instanced meshes and checks it against what the level already holds.

Everything is in metres on the street's own axes (x east, y north), yaw anticlockwise from east, like street_debris_plan.py.

CARS. A slot is (x, y, yaw_deg, body, state): a body of BODIES (nine, #628), a state of STATES ("parked", "abandoned", "shot_up",
"burnt", "husk", "crushed", "flipped": new to wrecked, then the ways a car ends in a fight). The cars face +X at yaw 0. The plan picks the variant of each slot (the paint of a
parked or abandoned car, slate blue, oxblood or dust ivory; a burnt or husk car has one per body) from its own random stream,
so that no two cars within NEIGHBOUR_M of each other are the same variant and the paints are spread as evenly as that allows. A slot with no free variant is a PlanError: move a
slot or change its body.

POLES. A line of poles along one side of the street at about POLE_LINE["spacing"] metres, each a kit variant (upright, leaning
towards the street, or snapped with its upper part fallen across it), with a span of cable between each two. Poles stand with
their crossarm across the line, so a pole at yaw 90 has its line running north and its arm east-west; the kit's lean is towards
local +Y, which at yaw 90 is west, towards the road when the line is on the east side. A span is the kit's 35 m mesh when both
poles are upright and 35 m apart; otherwise it is generated for the pair (span_config: the three conductors run from the first
pole's insulators to the next one's, as the kit's generator, D:/Contention/work/assets-r9/source/make_span.py, takes them), and is a
"severed" span (the outer conductors down on the ground, the middle one dragged to the stump) when one end is snapped.

CLEARANCE. Everything that stands is a capsule (a segment with a radius; a circle is one with both ends the same): a car's
body, a pole's foot, a snapped pole's fallen part. conflicts() says what a capsule overlaps among circles (heaps, craters,
trees), boxes (buildings, walls, barriers, debris fields) and other capsules, each with a name.
"""
import json
import math
import random

SEED = 543
NEIGHBOUR_M = 25.0   # cars this close are neighbours: they are never the same variant
CAR_MARGIN_M = 0.3   # clear space kept between a car and what it must not overlap
POLE_MARGIN_M = 0.2

# The civilian fleet (#628: Codex runs 12-civ and 12-civ-b, D:/Contention/work/assets-r12-civ, -civ-b): nine bodies, seven states each. The
# first two bodies and their parked, abandoned, burnt and husk states are round nine's (#543, D:/Contention/work/assets-r9).
BODIES = ("saloon", "hatch", "panel_van", "box_lorry", "mpv", "estate", "minibus", "pickup", "city_bus")
STATES = ("parked", "abandoned", "shot_up", "burnt", "husk", "crushed", "flipped")
# The paints of a parked or abandoned car: the asset id is <body>_<state><suffix>. Round nine's two bodies have three of each; the
# other seven have two parked paints and one abandoned look. A shot-up, burnt, husk, crushed or flipped car has one per body.
PAINTS = {
    ("saloon", "parked"): ("", "_oxblood", "_ivory"), ("saloon", "abandoned"): ("", "_oxblood", "_ivory"),
    ("hatch", "parked"): ("", "_slate", "_ivory"), ("hatch", "abandoned"): ("", "_slate", "_ivory"),
    ("panel_van", "parked"): ("", "_slate"), ("box_lorry", "parked"): ("", "_ivory"), ("mpv", "parked"): ("", "_blue"),
    ("estate", "parked"): ("", "_silver"), ("minibus", "parked"): ("", "_teal"), ("pickup", "parked"): ("", "_oxblood"),
    ("city_bus", "parked"): ("", "_ochre"),
}
# The kit's variants, per (body, state), in the order the plan picks from.
VARIANTS = {(body, state): tuple(f"{body}_{state}{suffix}" for suffix in PAINTS.get((body, state), ("",)))
            for body in BODIES for state in STATES}
CAR_IDS = tuple(sorted({v for vs in VARIANTS.values() for v in vs}))
# A car's footprint (length, width) in metres by (body, state): the manifest's size_m (the largest of a state's paints), which for
# a burnt, husk, crushed or flipped car includes what has come off it or spread out (the saloon's bounds are 5.09 m long burnt
# against 4.26 m parked; a flipped lorry is 5.3 m wide); the imports' sizes, rounded up to 10 cm. Round nine's saloon and hatch
# parked, abandoned, burnt and husk keep their own figures.
FOOTPRINT = {
    ("saloon", "parked"): (4.3, 1.9), ("saloon", "abandoned"): (4.3, 2.05), ("saloon", "shot_up"): (4.3, 2.1),
    ("saloon", "burnt"): (5.1, 2.2), ("saloon", "husk"): (4.9, 2.2), ("saloon", "crushed"): (4.3, 2.5),
    ("saloon", "flipped"): (4.3, 2.1),
    ("hatch", "parked"): (3.65, 1.8), ("hatch", "abandoned"): (3.65, 1.95), ("hatch", "shot_up"): (3.7, 2.0),
    ("hatch", "burnt"): (3.65, 2.0), ("hatch", "husk"): (3.65, 2.1), ("hatch", "crushed"): (3.7, 2.4),
    ("hatch", "flipped"): (3.7, 2.1),
    ("panel_van", "parked"): (5.2, 2.4), ("panel_van", "abandoned"): (5.2, 2.4), ("panel_van", "shot_up"): (5.2, 2.7),
    ("panel_van", "burnt"): (5.2, 2.3), ("panel_van", "husk"): (5.3, 2.4), ("panel_van", "crushed"): (5.3, 2.8),
    ("panel_van", "flipped"): (5.3, 4.1),
    ("box_lorry", "parked"): (7.0, 2.9), ("box_lorry", "abandoned"): (7.0, 2.9), ("box_lorry", "shot_up"): (7.0, 3.2),
    ("box_lorry", "burnt"): (7.0, 2.8), ("box_lorry", "husk"): (7.2, 2.7), ("box_lorry", "crushed"): (7.1, 3.4),
    ("box_lorry", "flipped"): (7.0, 5.3),
    ("mpv", "parked"): (4.6, 2.2), ("mpv", "abandoned"): (4.6, 2.2), ("mpv", "shot_up"): (4.6, 2.6),
    ("mpv", "burnt"): (4.6, 2.2), ("mpv", "husk"): (4.7, 2.2), ("mpv", "crushed"): (4.7, 2.7), ("mpv", "flipped"): (4.7, 3.2),
    ("estate", "parked"): (4.7, 2.2), ("estate", "abandoned"): (4.7, 2.2), ("estate", "shot_up"): (4.7, 2.5),
    ("estate", "burnt"): (4.7, 2.2), ("estate", "husk"): (4.8, 2.2), ("estate", "crushed"): (4.8, 2.7),
    ("estate", "flipped"): (4.7, 3.2),
    ("minibus", "parked"): (5.5, 2.5), ("minibus", "abandoned"): (5.5, 2.5), ("minibus", "shot_up"): (5.5, 2.8),
    ("minibus", "burnt"): (5.5, 2.4), ("minibus", "husk"): (5.6, 2.5), ("minibus", "crushed"): (5.6, 2.9),
    ("minibus", "flipped"): (5.6, 4.1),
    ("pickup", "parked"): (4.9, 2.2), ("pickup", "abandoned"): (4.9, 2.2), ("pickup", "shot_up"): (4.9, 2.6),
    ("pickup", "burnt"): (4.9, 2.2), ("pickup", "husk"): (5.0, 2.3), ("pickup", "crushed"): (5.0, 2.7),
    ("pickup", "flipped"): (4.9, 3.5),
    ("city_bus", "parked"): (10.8, 3.1), ("city_bus", "abandoned"): (10.8, 3.1), ("city_bus", "shot_up"): (10.8, 3.4),
    ("city_bus", "burnt"): (10.8, 2.9), ("city_bus", "husk"): (10.9, 2.9), ("city_bus", "crushed"): (10.9, 3.4),
    ("city_bus", "flipped"): (10.8, 5.2),
}

# The poles (art round 9). The terminals are the three insulator centres of a complete pole, in the pole's own frame (x along
# the line, y along the crossarm, z up; placement_datums.json). The three conductors of a span run between terminals of the
# same index.
POLE_IDS = ("pole_concrete_upright", "pole_concrete_leaning", "pole_concrete_snapped",
            "pole_timber_upright", "pole_timber_leaning", "pole_timber_snapped")
_UPRIGHT = ((0.0, -0.79, 9.015), (0.0, 0.0, 9.015), (0.0, 0.79, 9.015))
TERMINALS = {
    "pole_concrete_upright": _UPRIGHT,
    "pole_timber_upright": _UPRIGHT,
    "pole_concrete_leaning": ((0.0, 1.8802502, 8.8520613), (0.0, 2.6357310, 8.6210883), (0.0, 3.3912117, 8.3901148)),
    "pole_timber_leaning": ((0.0, 2.6446033, 8.6545019), (0.0, 3.3770785, 8.3585625), (0.0, 4.1095538, 8.0626235)),
}
# A snapped pole's stump: where a severed span's far end is tied (the kit's stump is 3.25 m high), and the part that has
# fallen, a capsule from the stump to its far end (the mesh's bounds, measured from the GLB: x -0.8..3.9, y -0.7..6.3).
STUMP_TERMINALS = ((0.0, -0.4, 2.9), (0.0, 0.0, 2.9), (0.0, 0.4, 2.9))
FALLEN = {"pole_concrete_snapped": ((0.0, 0.0), (3.7, 6.0), 0.35), "pole_timber_snapped": ((0.0, 0.0), (3.7, 6.0), 0.35)}
POLE_FOOT_R = 0.45
PREMADE_SPAN = "cable_span_35m"   # the kit's span between two upright poles 35 m apart
PREMADE_LENGTH_M = 35.0
GENERATED_PREFIX = "cable_gen_"   # <prefix><first pole index><second>: spans made by the kit's generator for a pair
SAG_PER_35M_M = 1.5               # the generator's sag for a 35 m span, scaled with the square of the length
PLACEMENT_YAW_DEG = 90.0          # a pole line that runs north: the mesh's +X is north, +Y is west


class PlanError(ValueError):
    """The slots, line or obstacles handed to this module are not usable."""


def _finite(values, what):
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
        raise PlanError(f"{what}: {values!r} has a value that is not a finite number")


# ---- shapes --------------------------------------------------------------------------------------------------------------

def capsule(x0, y0, x1, y1, radius):
    return ("capsule", x0, y0, x1, y1, radius)


def circle(x, y, radius):
    return capsule(x, y, x, y, radius)


def box(x0, y0, x1, y1):
    if x0 > x1 or y0 > y1:
        raise PlanError(f"box ({x0:g}, {y0:g}, {x1:g}, {y1:g}) has its corners the wrong way round")
    return ("box", x0, y0, x1, y1)


def car_capsule(x, y, yaw_deg, body, state):
    """The capsule a car occupies: its footprint's rounded rectangle, a segment along its length with half the width as radius."""
    length, width = FOOTPRINT[(body, state)]
    half = max(0.0, (length - width) / 2.0)
    a = math.radians(yaw_deg)
    dx, dy = math.cos(a) * half, math.sin(a) * half
    return capsule(x - dx, y - dy, x + dx, y + dy, width / 2.0)


def _point_segment(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0.0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / length2))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def _ccw(ax, ay, bx, by, cx, cy):
    return (cy - ay) * (bx - ax) > (by - ay) * (cx - ax)


def _crosses(a, b):
    (ax, ay, bx, by), (cx, cy, dx, dy) = a, b
    return (_ccw(ax, ay, cx, cy, dx, dy) != _ccw(bx, by, cx, cy, dx, dy)
            and _ccw(ax, ay, bx, by, cx, cy) != _ccw(ax, ay, bx, by, dx, dy))


def segment_distance(a, b):
    """The shortest distance between two segments (x0, y0, x1, y1)."""
    if _crosses(a, b):
        return 0.0
    return min(_point_segment(a[0], a[1], *b), _point_segment(a[2], a[3], *b),
               _point_segment(b[0], b[1], *a), _point_segment(b[2], b[3], *a))


def _box_distance(px, py, rect):
    _k, x0, y0, x1, y1 = rect
    return math.hypot(max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1))


def overlaps(shape, other, margin=0.0):
    """True when two shapes are closer than margin (capsule radii included; two boxes are not compared)."""
    if shape[0] == "box" and other[0] == "box":
        raise PlanError("two boxes are not compared")
    if shape[0] == "box":
        shape, other = other, shape
    if other[0] == "box":
        # A capsule against a box: sampled along the capsule's segment every 0.25 m, which is finer than any margin here.
        _k, x0, y0, x1, y1, r = shape
        steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.25))
        return any(_box_distance(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps, other) < r + margin
                   for i in range(steps + 1))
    return segment_distance(shape[1:5], other[1:5]) < shape[5] + other[5] + margin


def conflicts(shape, obstacles, margin):
    """The names of the obstacles ((name, shape)) a shape is within margin of."""
    return [name for name, other in obstacles if overlaps(shape, other, margin)]


# ---- cars ----------------------------------------------------------------------------------------------------------------

def cars(slots, seed=SEED):
    """slots: [(x, y, yaw_deg, body, state)]. Returns [{"x", "y", "yaw_deg", "body", "state", "id"}] in the same order, each with
    the variant id the plan picked: no two cars within NEIGHBOUR_M of each other have the same id, and of the free ones the least
    used so far. Raises PlanError for a
    slot that is not usable or has no free variant."""
    rng = random.Random(seed)
    out = []
    for i, slot in enumerate(slots):
        if len(slot) != 5:
            raise PlanError(f"car slot {i}: expected (x, y, yaw_deg, body, state), got {slot!r}")
        x, y, yaw, body, state = slot
        _finite((x, y, yaw), f"car slot {i}")
        if (body, state) not in VARIANTS:
            raise PlanError(f"car slot {i}: ({body!r}, {state!r}) is not one of {sorted(VARIANTS)}")
        near = {c["id"] for c in out if math.hypot(c["x"] - x, c["y"] - y) < NEIGHBOUR_M}
        free = [v for v in VARIANTS[(body, state)] if v not in near]
        pick = rng.random()   # drawn always: a slot with one variant must not shift the stream
        used = [c["id"] for c in out]
        # The least used variant so far among the free ones (a street of one paint is a lot, not a street), the draw choosing
        # between equals.
        fewest = min((used.count(v) for v in free), default=0)
        free = [v for v in free if used.count(v) == fewest]
        if not free:
            raise PlanError(f"car slot {i} ({body} {state} at {x:g}, {y:g}): every variant is already within "
                            f"{NEIGHBOUR_M:g} m: change its body or state, or move it")
        out.append({"x": float(x), "y": float(y), "yaw_deg": float(yaw), "body": body, "state": state,
                    "id": free[int(pick * len(free)) % len(free)]})
    return out


SCORCH_STATES = ("burnt", "husk")   # the cars with a dark scorch stain under them (round ten, #599)


def scorch_slots(planned):
    """[(x, y, yaw_deg)] where the scorch stain lies: under each planned car that is burnt or husk, at its place and yaw."""
    return [(c["x"], c["y"], c["yaw_deg"]) for c in planned if c["state"] in SCORCH_STATES]


def check_cars(planned):
    """The problems of a planned car list: two neighbours of one variant, or two cars on one another. [] when it is fine."""
    problems = []
    for i, a in enumerate(planned):
        for b in planned[i + 1:]:
            near = math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < NEIGHBOUR_M
            if near and a["id"] == b["id"]:
                problems.append(f"{a['id']} twice within {NEIGHBOUR_M:g} m: ({a['x']:g}, {a['y']:g}) and ({b['x']:g}, {b['y']:g})")
            if overlaps(car_capsule(a["x"], a["y"], a["yaw_deg"], a["body"], a["state"]),
                        car_capsule(b["x"], b["y"], b["yaw_deg"], b["body"], b["state"])):
                problems.append(f"{a['id']} at ({a['x']:g}, {a['y']:g}) overlaps {b['id']} at ({b['x']:g}, {b['y']:g})")
    return problems


# ---- poles and cables ----------------------------------------------------------------------------------------------------

def _to_sim(x, y, yaw_deg, a, b):
    """A point (a, b) in a placed mesh's own frame (x forward, y left) in sim metres, for the mesh at (x, y) with this yaw."""
    r = math.radians(yaw_deg)
    return (x + a * math.cos(r) - b * math.sin(r), y + a * math.sin(r) + b * math.cos(r))


def _terminals(pole_id):
    if pole_id in TERMINALS:
        return TERMINALS[pole_id]
    if pole_id in FALLEN:
        return STUMP_TERMINALS
    raise PlanError(f"pole {pole_id!r} is not one of {', '.join(POLE_IDS)}")


def _upright(pole_id):
    return pole_id.endswith("_upright")


def _snapped(pole_id):
    return pole_id.endswith("_snapped")


def pole_line(x, y0, spacing, pole_ids):
    """The poles of a line that starts at (x, y0) and runs north every `spacing` metres, and the spans between them.
    Returns {"poles": [{"id", "x", "y", "yaw_deg"}], "spans": [{"id", "x", "y", "yaw_deg", "generated"}]}: a span's x, y is its
    mesh's pivot (the kit's spans are centred on the plan midpoint of their ends, at the ground). A snapped pole may only be
    last. Raises PlanError when no two neighbouring poles differ, or a pole is unknown."""
    _finite((x, y0, spacing), "pole line")
    if spacing <= 0 or len(pole_ids) < 2:
        raise PlanError("a pole line needs a spacing above 0 and at least two poles")
    for i, pid in enumerate(pole_ids):
        _terminals(pid)
        if _snapped(pid) and i != len(pole_ids) - 1:
            raise PlanError(f"pole {i} ({pid}) is snapped and not last: the span beyond it would hang from nothing")
        if i and pole_ids[i - 1] == pid:
            raise PlanError(f"poles {i - 1} and {i} are both {pid}")
    poles = [{"id": pid, "x": x, "y": y0 + i * spacing, "yaw_deg": PLACEMENT_YAW_DEG} for i, pid in enumerate(pole_ids)]
    spans = []
    for i in range(len(poles) - 1):
        a, b = poles[i], poles[i + 1]
        generated = not (_upright(a["id"]) and _upright(b["id"]) and abs(spacing - PREMADE_LENGTH_M) < 1e-6)
        if generated:
            config = span_config(poles, i)
            mx, my = span_pivot(config)   # the pole line's own frame: x along the line (north, sim y), y west of it
            spans.append({"id": f"{GENERATED_PREFIX}{i}{i + 1}", "x": x - my, "y": mx, "yaw_deg": PLACEMENT_YAW_DEG,
                          "generated": True})
        else:
            spans.append({"id": PREMADE_SPAN, "x": x, "y": (a["y"] + b["y"]) / 2.0, "yaw_deg": PLACEMENT_YAW_DEG,
                          "generated": False})
    return {"poles": poles, "spans": spans}


def span_config(poles, i):
    """The settings the kit's generator takes (make_span.py: starts, ends, sag_m, mode, ground_z_m) for the span from pole i to
    pole i + 1 of `poles` (pole_line's), in the line's own frame: x is the pole's y along the line, y across it (west), z up.
    Run it with: ./source/run.ps1 span -Select 'cable_gen_<i><i+1> <this file>' from a copy of the pack."""
    a, b = poles[i], poles[i + 1]
    length = b["y"] - a["y"]
    return {"starts": [[a["y"] + tx, ty, tz] for tx, ty, tz in _terminals(a["id"])],
            "ends": [[b["y"] + tx, ty, tz] for tx, ty, tz in _terminals(b["id"])],
            "sag_m": round(SAG_PER_35M_M * (length / PREMADE_LENGTH_M) ** 2, 3),
            "mode": "severed" if _snapped(b["id"]) or _snapped(a["id"]) else "intact", "ground_z_m": 0}


def span_pivot(config):
    """(x, y) of a generated span's mesh: the plan centre of its six terminals, as make_span.py computes it."""
    points = [*config["starts"], *config["ends"]]
    return sum(p[0] for p in points) / 6.0, sum(p[1] for p in points) / 6.0


def pole_shapes(planned_poles):
    """[(name, capsule)] a line of planned poles occupies on the ground: each pole's foot, and a snapped pole's fallen part."""
    out = []
    for p in planned_poles:
        out.append((f"{p['id']} at ({p['x']:g}, {p['y']:g})", circle(p["x"], p["y"], POLE_FOOT_R)))
        if p["id"] in FALLEN:
            (ax, ay), (bx, by), r = FALLEN[p["id"]]
            x0, y0 = _to_sim(p["x"], p["y"], p["yaw_deg"], ax, ay)
            x1, y1 = _to_sim(p["x"], p["y"], p["yaw_deg"], bx, by)
            out.append((f"fallen part of {p['id']} at ({p['x']:g}, {p['y']:g})", capsule(x0, y0, x1, y1, r)))
    return out


def dump_span_configs(poles, path):
    """Write each generated span's settings to `path` + <index>.json (the generator's input), newline-clean."""
    for i in range(len(poles) - 1):
        with open(f"{path}{i}{i + 1}.json", "w", encoding="utf-8", newline="") as f:
            json.dump(span_config(poles, i), f, indent=1)
