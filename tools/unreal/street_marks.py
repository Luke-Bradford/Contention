"""Where the look-dev street's yard ground has been lived on and fought over (#592): dark wet ground at the feet of buildings,
churned bare soil in and round craters, soot round the damage, and dark soil with leaf litter under trees. All of it is
derived from positions the level already knows, not from noise: the buildings' footprints, the craters of
street_fought_plan.py, the damage list, the trees. street_ground.py draws it in the yard-ground material.
Plain Python, no Unreal, so the rules have tests (test_street_marks.py).

Everything is in metres on the street's own axes (x east, y north). The marks are computed twice from one list: here (marks(),
for the tests) and in the material (hlsl(): the same formulas, written out per footprint, crater, damage and tree disc,
with the quick noise field moving every edge a little). marks() leaves that noise out (Rough = 0.5).

  footprints  (x0, y0, x1, y1): a building's ground plan
  craters     (x, y, radius): shell craters in soil
  damage      (x, y, radius, weight): as street_debris_plan
  trees       (x, y): trunk positions; trees within MERGE_M of one another share one disc

marks() returns (foot, churn, soot, litter), each 0..1:
  foot    dark, damp ground: within FOOT_M of a footprint, and round each crater's rim (the water that stands in it)
  churn   bare, churned soil: inside a crater, fading out over CHURN_FADE of its radius, and a strip along each footprint
  soot    black dust: round each damage, down to nothing at its radius, as heavy as its weight
  litter  darker soil and leaf litter: under each tree's crown disc
"""
import math

MAX_FOOTPRINTS = 12
MAX_CRATERS = 40
MAX_DAMAGE = 24
MAX_TREES = 160
MAX_COORD_M = 2000.0
MAX_RADIUS_M = 100.0

FOOT_M = (0.5, 6.5)          # metres from a footprint: full darkness inside the first, none past the second
FOOT_ROUGH_M = 1.0           # how far the quick field moves each edge (metres; half of it each way)
STRIP_M = (0.3, 2.2)         # the bare strip along a building's foot (the drip line and the foot traffic): full to none
CRATER_RIM = (1.0, 2.1)      # the damp ring round a crater, in its radii from the centre: full darkness to none
CRATER_CHURN = (0.55, 1.25)  # churned bare soil, in radii from the centre: full inside the first, none past the second
SOOT_POWER = 1.0             # the falloff's curve: soot hugs the damage's centre, it does not fill its radius
SOOT_MAX = 1.6               # what the heaviest damage (weight 1) leaves
TREE_RADIUS_M = 2.4          # a lone tree's litter disc: round the trunk, well inside the crown
MERGE_M = 3.5                # trees this close share a disc (cost: one loop pass per disc)
TREE_FADE = (0.2, 1.2)       # in disc radii from the centre: full litter to none (a wide, soft edge: it must not read as a disc)


class MarksError(ValueError):
    """The positions handed to this module are not usable."""


def _num(value, what, limit=MAX_COORD_M):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > limit:
        raise MarksError(f"{what}: {value!r} is not a finite number within {limit:g}")
    return float(value)


def check(footprints, craters, damage, trees):
    """The four lists as checked tuples, trees merged into discs: (footprints, craters, damage, discs), or MarksError.
    discs are (x, y, radius)."""
    if len(footprints) > MAX_FOOTPRINTS or len(craters) > MAX_CRATERS or len(damage) > MAX_DAMAGE:
        raise MarksError(f"too many marks: {len(footprints)} footprints (max {MAX_FOOTPRINTS}), {len(craters)} craters "
                         f"(max {MAX_CRATERS}), {len(damage)} damage (max {MAX_DAMAGE})")
    fp = []
    for i, r in enumerate(footprints):
        if len(r) != 4:
            raise MarksError(f"footprint {i}: expected (x0, y0, x1, y1), got {r!r}")
        x0, y0, x1, y1 = (_num(v, f"footprint {i}") for v in r)
        if x0 >= x1 or y0 >= y1:
            raise MarksError(f"footprint {i}: {r!r} has no area")
        fp.append((x0, y0, x1, y1))
    cr = []
    for i, c in enumerate(craters):
        if len(c) != 3:
            raise MarksError(f"crater {i}: expected (x, y, radius), got {c!r}")
        x, y, r = (_num(v, f"crater {i}") for v in c)
        if not 0.0 < r <= MAX_RADIUS_M:
            raise MarksError(f"crater {i}: radius {r:g} is not within 0..{MAX_RADIUS_M:g}")
        cr.append((x, y, r))
    dm = []
    for i, d in enumerate(damage):
        if len(d) != 4:
            raise MarksError(f"damage {i}: expected (x, y, radius, weight), got {d!r}")
        x, y, r, w = (_num(v, f"damage {i}") for v in d)
        if not 0.0 < r <= MAX_RADIUS_M or not 0.0 < w <= 1.0:
            raise MarksError(f"damage {i}: radius {r:g} must be within 0..{MAX_RADIUS_M:g} and weight {w:g} within 0..1")
        dm.append((x, y, r, w))
    pts = []
    for i, t in enumerate(trees):
        if len(t) != 2:
            raise MarksError(f"tree {i}: expected (x, y), got {t!r}")
        pts.append((_num(t[0], f"tree {i}"), _num(t[1], f"tree {i}")))
    discs = merge_trees(pts)
    if len(discs) > MAX_TREES:
        raise MarksError(f"{len(discs)} tree discs: at most {MAX_TREES}")
    return fp, cr, dm, discs


def merge_trees(points):
    """Trees as discs (x, y, radius): a tree within MERGE_M of an earlier disc's centre joins it (the first tree is the
    centre, in the order given), so a clump is one disc and the material loops once for it."""
    discs = []
    for x, y in points:
        for dx, dy, _r in discs:
            if math.hypot(x - dx, y - dy) < MERGE_M:
                break
        else:
            discs.append((x, y, TREE_RADIUS_M))
    return discs


def smooth(lo, hi, v):
    """HLSL smoothstep(lo, hi, v)."""
    t = min(1.0, max(0.0, (v - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def box_distance(x, y, rect):
    """Metres from (x, y) to the rectangle: negative inside (the depth in from its edge)."""
    x0, y0, x1, y1 = rect
    qx, qy = abs(x - (x0 + x1) / 2) - (x1 - x0) / 2, abs(y - (y0 + y1) / 2) - (y1 - y0) / 2
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)


def marks(x, y, footprints, craters, damage, discs):
    """(foot, churn, soot, litter) at (x, y). Arguments are check()'s results; the quick noise is taken as 0.5 (no move)."""
    foot = churn = soot = litter = 0.0
    for rect in footprints:
        d = box_distance(x, y, rect)
        foot = max(foot, 1.0 - smooth(*FOOT_M, d))
        churn = max(churn, 1.0 - smooth(*STRIP_M, d))
    for cx, cy, r in craters:
        d = math.hypot(x - cx, y - cy) / r
        foot = max(foot, 1.0 - smooth(CRATER_RIM[0], CRATER_RIM[1], d))
        churn = max(churn, 1.0 - smooth(CRATER_CHURN[0], CRATER_CHURN[1], d))
    for dx, dy, r, w in damage:
        d = math.hypot(x - dx, y - dy) / r
        soot += (1.0 - smooth(0.0, 1.0, d)) ** SOOT_POWER * w * SOOT_MAX
    for tx, ty, r in discs:
        d = math.hypot(x - tx, y - ty) / r
        litter = max(litter, 1.0 - smooth(TREE_FADE[0], TREE_FADE[1], d))
    return foot, churn, min(soot, 1.0), litter


def hlsl(footprints, craters, damage, discs):
    """The body of a material Custom node that returns float4(foot, churn, soot, litter), as marks() does. Inputs: WX, WY
    (world position, centimetres; the level's world Y runs south) and Rough (the quick field, 0..1: it moves every edge
    by up to half of FOOT_ROUGH_M each way in metres, or in radii for a crater and a disc). The arguments are check()'s results."""
    lines = ["float2 p = float2(WX, -WY) * 0.01;",   # street_wear.world_cm() undone
             f"float jit = (Rough - 0.5) * {FOOT_ROUGH_M:.3f};",
             "float foot = 0.0; float churn = 0.0; float soot = 0.0; float litter = 0.0;"]
    for x0, y0, x1, y1 in footprints:
        lines.append(f"{{ float2 q = abs(p - float2({(x0 + x1) / 2:.3f}, {(y0 + y1) / 2:.3f}))"
                     f" - float2({(x1 - x0) / 2:.3f}, {(y1 - y0) / 2:.3f});"
                     " float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) + jit;"
                     f" foot = max(foot, 1.0 - smoothstep({FOOT_M[0]:.3f}, {FOOT_M[1]:.3f}, d));"
                     f" churn = max(churn, 1.0 - smoothstep({STRIP_M[0]:.3f}, {STRIP_M[1]:.3f}, d)); }}")
    for cx, cy, r in craters:
        lines.append(f"{{ float d = length(p - float2({cx:.3f}, {cy:.3f})) / {r:.3f} + jit * {1.0 / r:.4f};"
                     f" foot = max(foot, 1.0 - smoothstep({CRATER_RIM[0]:.3f}, {CRATER_RIM[1]:.3f}, d));"
                     f" churn = max(churn, 1.0 - smoothstep({CRATER_CHURN[0]:.3f}, {CRATER_CHURN[1]:.3f}, d)); }}")
    for dx, dy, r, w in damage:
        lines.append(f"{{ float d = length(p - float2({dx:.3f}, {dy:.3f})) / {r:.3f};"
                     f" soot += pow(1.0 - smoothstep(0.0, 1.0, d), {SOOT_POWER:.3f}) * {w * SOOT_MAX:.4f}; }}")
    for tx, ty, r in discs:
        lines.append(f"{{ float d = length(p - float2({tx:.3f}, {ty:.3f})) / {r:.3f} + jit * {1.0 / r:.4f};"
                     f" litter = max(litter, 1.0 - smoothstep({TREE_FADE[0]:.3f}, {TREE_FADE[1]:.3f}, d)); }}")
    lines.append("return float4(foot, churn, saturate(soot), litter);")
    return "\n".join(lines)
