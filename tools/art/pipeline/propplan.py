"""Rules for the street props that need no Blender (#541: barriers, yard wall, fences), so they have unit tests.

Everything here is plain numbers and lists: which wall panels have fallen, where a barrier is chipped, which wires
make a fence's mesh. street_props_kit.py turns the results into geometry. Art geometry, not simulation state
(ADR-0003 does not apply): `rng` is a `random.Random` seeded by the asset's seed.
"""
from __future__ import annotations

import math

# The look-dev street's carriageway lies this far below the level placed assets stand on (z = 0, the verge):
# ROAD_TOP in tools/unreal/setup_street_map.py. A prop that stands on the road is built with its base here.
ROAD_TOP_M = -0.13


def loft_faces(rings: int, points: int) -> list:
    """Faces of a closed skin over `rings` cross-sections of `points` vertices each, as tuples of (ring, point):
    a quad between each pair of neighbouring rings and points, and one cap at each end."""
    if rings < 2 or points < 3:
        raise ValueError("a loft needs at least two rings of at least three points")
    faces = [tuple((0, p) for p in reversed(range(points)))]
    for r in range(rings - 1):
        for p in range(points):
            q = (p + 1) % points
            faces.append(((r, p), (r, q), (r + 1, q), (r + 1, p)))
    faces.append(tuple((rings - 1, p) for p in range(points)))
    return faces


# --- precast road barrier -------------------------------------------------------------------------------------

# Cross-section (y across, z up), metres: a wide toe, a sloped foot, a steep stem. Generic; no maker's profile.
BARRIER_PROFILE = ((-0.30, 0.0), (0.30, 0.0), (0.30, 0.075), (0.125, 0.33),
                   (0.075, 0.81), (-0.075, 0.81), (-0.125, 0.33), (-0.30, 0.075))
BARRIER_STEP = 0.05          # metres between cross-sections along the barrier
BARRIER_SLOT = (0.55, 0.85)  # a lifting slot under the barrier, this far from each end
SLOT_HEIGHT = 0.10
CHIP_KINDS = ("top_right", "top_left", "toe_right", "toe_left")
_CHIP_POINTS = {"top_right": (4,), "top_left": (5,), "toe_right": (1, 2), "toe_left": (0, 7)}
MIN_HALF_WIDTH = 0.01        # a chip never takes a point across the centre line


def barrier_rings(length: float, rng, damage: float):
    """Cross-sections of a barrier `length` metres long, and the chips knocked out of it.

    Returns (rings, chips): rings is [(x, ((y, z), ...))] with x rising from 0 to length in steps of about
    BARRIER_STEP and eight points in the order of BARRIER_PROFILE; chips is [(x, kind, depth)] with kind one of
    CHIP_KINDS. Rules: a chip only removes concrete (no point moves outside the whole profile, none crosses the
    centre line or goes below the ground); under each lifting slot the base is raised by SLOT_HEIGHT;
    damage = 0 gives no chips; about ten chips at damage = 1, a third of them at the ends."""
    if not 1.5 <= length <= 6.0:
        raise ValueError("barrier length must be 1.5..6 m")
    if not 0.0 <= damage <= 1.0:
        raise ValueError("damage must be 0..1")
    chips = []
    for _ in range(round(damage * 10)):
        end = rng.random() < 0.33
        x = rng.choice((0.0, length)) if end else rng.uniform(0.0, length)
        chips.append((x, rng.choice(CHIP_KINDS), rng.uniform(0.03, 0.12), rng.uniform(0.08, 0.35)))
    steps = round(length / BARRIER_STEP)
    slots = (BARRIER_SLOT, (length - BARRIER_SLOT[1], length - BARRIER_SLOT[0]))
    rings = []
    for k in range(steps + 1):
        x = length * k / steps
        pts = [list(p) for p in BARRIER_PROFILE]
        if any(a < x < b for a, b in slots):
            # the base lifts to SLOT_HEIGHT; the toe's corners move in along the foot's slope to stay on the profile
            (y2, z2), (y3, z3) = BARRIER_PROFILE[2], BARRIER_PROFILE[3]
            at_slot = y2 + (y3 - y2) * (SLOT_HEIGHT - z2) / (z3 - z2)
            lip = y2 + (y3 - y2) * (SLOT_HEIGHT + 0.01 - z2) / (z3 - z2)
            pts[0], pts[1] = [-at_slot, SLOT_HEIGHT], [at_slot, SLOT_HEIGHT]
            pts[2], pts[7] = [lip, SLOT_HEIGHT + 0.01], [-lip, SLOT_HEIGHT + 0.01]
        for cx, kind, depth, half in chips:
            w = max(0.0, 1.0 - abs(x - cx) / half)
            if w <= 0.0:
                continue
            bite = depth * w ** 0.6 * rng.uniform(0.7, 1.0)   # ragged along its length
            for i in _CHIP_POINTS[kind]:
                side = 1.0 if pts[i][0] > 0 else -1.0
                if kind.startswith("top"):
                    pts[i][1] -= bite
                    pts[i][0] = side * max(MIN_HALF_WIDTH, abs(pts[i][0]) - 0.4 * bite)
                else:
                    pts[i][0] = side * max(0.15, abs(pts[i][0]) - 1.5 * bite)
        rings.append((x, tuple((y, z) for y, z in pts)))
    return rings, [(x, kind, depth) for x, kind, depth, _ in chips]


# --- concrete panel yard wall ---------------------------------------------------------------------------------

PANEL_STATES = ("whole", "lean", "cracked", "holed", "fallen", "missing")
GONE = ("fallen", "missing")   # states that leave the bay open


def wall_states(panels: int, rng, damage: float) -> list:
    """The state of each panel of a wall segment, in order.

    Rules: the first and last panels stand (whole or leaning), so two segments always meet at a standing panel;
    damage = 0 leaves every panel whole; otherwise about `damage` of the panels are damaged, at least one;
    never three panels in a row gone (the middle one of a longer run is holed instead)."""
    if panels < 3:
        raise ValueError("a wall segment needs at least three panels")
    if not 0.0 <= damage <= 1.0:
        raise ValueError("damage must be 0..1")
    states = ["whole"] * panels
    if damage == 0.0:
        return states
    inner = list(range(1, panels - 1))
    for i in rng.sample(inner, min(len(inner), max(1, round(panels * damage)))):
        states[i] = rng.choice(("lean", "cracked", "cracked", "holed", "holed", "fallen", "fallen", "missing"))
    for i in (0, panels - 1):
        if rng.random() < damage * 0.5:
            states[i] = "lean"
    for i in range(1, panels - 1):
        if states[i - 1] in GONE and states[i] in GONE and states[i + 1] in GONE:
            states[i] = "holed"
    return states


def hole_keep(nu: int, nv: int, rng):
    """keep(i, j) for a panel of nu by nv cells with one ragged hole through it. The outermost ring of cells is
    always kept (the panel's rim is what still holds it in its posts), and the hole is never empty."""
    if nu < 5 or nv < 5:
        raise ValueError("a holed panel needs at least 5 by 5 cells")
    cu, cv = rng.uniform(0.3, 0.7) * nu, rng.uniform(0.3, 0.7) * nv
    ru, rv = rng.uniform(0.18, 0.32) * nu, rng.uniform(0.18, 0.32) * nv
    lobes = [(rng.randint(2, 5), rng.uniform(0.0, 2 * math.pi), rng.uniform(0.08, 0.22)) for _ in range(3)]
    centre = (min(nu - 2, max(1, int(cu))), min(nv - 2, max(1, int(cv))))

    def keep(i, j):
        if i in (0, nu - 1) or j in (0, nv - 1):
            return True
        if (i, j) == centre:
            return False
        du, dv = (i + 0.5 - cu) / ru, (j + 0.5 - cv) / rv
        ang = math.atan2(dv, du)
        reach = 1.0 + sum(a * math.sin(n * ang + ph) for n, ph, a in lobes)
        return math.hypot(du, dv) > reach
    return keep


def crack_line(nu: int, nv: int, rng) -> list:
    """Where a panel broke in two: for each of nv rows, the column at which the break crosses it. It wanders by at
    most one cell a row and leaves at least one cell on each side."""
    if nu < 3 or nv < 1:
        raise ValueError("a cracked panel needs at least three columns and one row")
    col = rng.randint(max(1, nu // 3), max(1, min(nu - 1, 2 * nu // 3)))
    line = []
    for _ in range(nv):
        line.append(col)
        col = min(nu - 1, max(1, col + rng.choice((-1, 0, 0, 1))))
    return line


# --- fences ---------------------------------------------------------------------------------------------------

BAY_STATES = ("whole", "torn", "gone")
MAX_POST_LEAN = math.radians(14.0)   # a fence post at full slack
END_POST_SHARE = 0.25                # the first and last posts lean at most this share of it


def fence_plan(bays: int, rng, slack: float) -> dict:
    """A wire-mesh fence segment: how each post leans and how each bay's mesh hangs.

    Returns {"posts": [(lean_along, lean_across)] radians, bays + 1 of them,
             "bays": [{"state", "drop", "belly"}]}: `drop` is how far the top edge sags mid-bay and `belly` how far
    the mesh bulges out of the fence line, metres. Rules: slack = 0 gives upright posts and whole, taut bays; with
    slack above 0 and three or more bays at least one bay is torn or gone; the first and last posts lean least
    (a neighbouring segment starts there)."""
    if bays < 1:
        raise ValueError("a fence needs at least one bay")
    if not 0.0 <= slack <= 1.0:
        raise ValueError("slack must be 0..1")
    posts = []
    for i in range(bays + 1):
        limit = MAX_POST_LEAN * slack * (END_POST_SHARE if i in (0, bays) else 1.0)
        posts.append((rng.uniform(-limit, limit) * 0.4, rng.uniform(-limit, limit)))
    out = []
    for _ in range(bays):
        roll = rng.random()
        state = "gone" if roll < 0.10 * slack else "torn" if roll < 0.35 * slack else "whole"
        out.append({"state": state, "drop": slack * rng.uniform(0.04, 0.30), "belly": slack * rng.uniform(-0.18, 0.18)})
    if slack > 0.0 and bays >= 3 and all(b["state"] == "whole" for b in out):
        out[rng.randrange(1, bays - 1)]["state"] = "torn"
    return {"posts": posts, "bays": out}


def diamond_wires(width: float, height: float, pitch: float) -> list:
    """The wires of a diamond (chain-link) mesh filling a width by height rectangle: polylines of (u, v) points.

    Wires run at 45 degrees both ways, `pitch` metres apart, and both families cross on the same points; each
    polyline has a point every second crossing, starts and ends on the rectangle's edge and stays inside it."""
    if width <= 0 or height <= 0 or pitch <= 0:
        raise ValueError("width, height and pitch must be above 0")
    if (width + height) / pitch > 2000:
        raise ValueError("pitch is too fine for this size")
    gap = pitch * math.sqrt(2.0)   # between wires, measured along u; also the sample step along a wire
    wires = []
    for family in (1, -1):         # 1: v = u - c;  -1: v = c - u
        k0 = math.ceil(-height / gap) if family == 1 else 0
        k1 = math.floor((width if family == 1 else width + height) / gap)
        for k in range(k0, k1 + 1):
            c = k * gap
            u0, u1 = (max(0.0, c), min(width, c + height)) if family == 1 else (max(0.0, c - height), min(width, c))
            if u1 - u0 < 1e-6:
                continue
            n = max(1, math.ceil((u1 - u0) / gap - 1e-9))
            us = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
            wires.append([(u, min(height, max(0.0, (u - c) if family == 1 else (c - u)))) for u in us])
    return wires


PICKET_STATES = ("ok", "missing", "hanging", "broken")


def picket_states(count: int, rng, loss: float) -> list:
    """The state of each board of a picket fence. Boards go in runs of one to four (a fence loses boards where
    something went through it), and `loss` is about the share of boards that are not "ok"; loss = 0 loses none."""
    if count < 1:
        raise ValueError("a fence needs at least one board")
    if not 0.0 <= loss <= 0.9:
        raise ValueError("loss must be 0..0.9")
    states = []
    while len(states) < count:
        if rng.random() < loss / 2.5:   # a run averages 2.5 boards
            run = rng.randint(1, 4)
            states += [rng.choice(("missing", "missing", "missing", "hanging", "broken")) for _ in range(run)]
        else:
            states.append("ok")
    return states[:count]


# --- placement ------------------------------------------------------------------------------------------------

def bounds_size(points) -> tuple:
    """((size x, y, z), (min x, y, z)) of a set of (x, y, z) points: what the manifest's size_m is measured from.
    The importer refuses a mesh whose bounds are far from size_m, so a prop with a fallen part reports its real
    extent, not its nominal body."""
    pts = list(points)
    if not pts:
        raise ValueError("no points")
    lo = tuple(min(p[a] for p in pts) for a in range(3))
    hi = tuple(max(p[a] for p in pts) for a in range(3))
    return tuple(h - l for h, l in zip(hi, lo)), lo
