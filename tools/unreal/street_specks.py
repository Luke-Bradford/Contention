"""Fine break-up of the look-dev street's yard ground (#596): scattered flecks of bare soil and tufts of dead grass, a few
decimetres to a metre across, drawn into a texture the yard-ground material reads by world position. At the RTS camera
(150 m) the yard was one even khaki between the marks of #592; flecks this size read there as a grain, and because they are
scattered from a jittered grid (one chance per cell and kind, placed anywhere in it) they form no shape.
Where they lie follows use and damage, not noise: soil flecks thicken along the desire lines and near the damage, dead-grass
tufts thin out where the ground was burnt.

Plain Python, no Unreal, so the rules have tests (test_street_specks.py). Everything is in metres on the street's own axes
(x east, y north); the texture's top row is north.

  field(extent, px_per_m, soil_p, tuft_p): (width, height, rgba floats), R the soil flecks, G the tufts, B 0, A 1
    extent  (x0, y0, x1, y1) the metres the texture covers (the ground outside it has no flecks)
    soil_p, tuft_p  functions (x, y) -> chance 0..1 that a cell holds a fleck of that kind (checked at its centre)
"""
import math
import random

import street_debris_plan

CELL_M = 1.5               # one chance of each kind per cell; the fleck is jittered inside it
RADIUS_M = (0.35, 1.0)     # a fleck's long half-axis
ASPECT = (0.45, 1.0)       # its short axis, as a share of the long one
EDGE = (0.35, 1.0)         # its profile: full inside the first share of its radius, none at the second
MARGIN_M = 1.2             # nothing is drawn this near the extent's edge (a clamped lookup there reads zero)
SEED = 596
# Where they lie. Soil flecks: SOIL_BASE everywhere, up to SOIL_DAMAGE more at the heaviest damage (the debris plan's density), and
# up to SOIL_PATH more on a desire line, fading out over SOIL_PATH_M from its edge. Dead-grass tufts: TUFT_BASE where nothing was
# hit, fewer as the damage's density rises (none at 1 / TUFT_BURN).
SOIL_BASE, SOIL_DAMAGE, SOIL_PATH, SOIL_PATH_M = 0.07, 0.55, 0.35, (0.5, 4.0)
TUFT_BASE, TUFT_BURN = 0.30, 1.5
MAX_PIXELS = 4_000_000


class SpecksError(ValueError):
    """The extent or the density functions are not usable."""


def smooth(lo, hi, v):
    t = min(1.0, max(0.0, (v - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def chances(damage, path_distance):
    """(soil_p, tuft_p) for field(): damage is (x, y, radius, weight) as street_debris_plan.density takes it, path_distance(x, y) the
    metres to the nearest desire line's edge (negative on one)."""
    def soil_p(x, y):
        near = 1.0 - smooth(SOIL_PATH_M[0], SOIL_PATH_M[1], path_distance(x, y))
        return SOIL_BASE + SOIL_DAMAGE * street_debris_plan.density(x, y, 0.0, damage) + SOIL_PATH * near

    def tuft_p(x, y):
        return TUFT_BASE * (1.0 - min(1.0, TUFT_BURN * street_debris_plan.density(x, y, 0.0, damage)))
    return soil_p, tuft_p


def check_extent(extent, px_per_m):
    """(x0, y0, x1, y1, width_px, height_px), or SpecksError."""
    if len(extent) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in extent):
        raise SpecksError(f"extent {extent!r}: expected four finite numbers (x0, y0, x1, y1)")
    x0, y0, x1, y1 = (float(v) for v in extent)
    if x0 >= x1 or y0 >= y1:
        raise SpecksError(f"extent {extent!r} has no area")
    if not (isinstance(px_per_m, (int, float)) and 1.0 <= px_per_m <= 32.0):
        raise SpecksError(f"px_per_m {px_per_m!r}: expected 1 to 32")
    w, h = math.ceil((x1 - x0) * px_per_m), math.ceil((y1 - y0) * px_per_m)
    if w * h > MAX_PIXELS:
        raise SpecksError(f"{w} x {h} pixels is more than {MAX_PIXELS}: lower px_per_m or shrink the extent")
    return x0, y0, x1, y1, w, h


def flecks(extent, soil_p, tuft_p):
    """[(kind, x, y, long half-axis, short half-axis, angle)] for every fleck, kind 0 soil, 1 tuft, in cell order. Deterministic."""
    x0, y0, x1, y1 = extent[:4]
    rng = random.Random(SEED)
    out = []
    nx, ny = int((x1 - x0) / CELL_M), int((y1 - y0) / CELL_M)
    for j in range(ny):
        for i in range(nx):
            cx, cy = x0 + (i + 0.5) * CELL_M, y0 + (j + 0.5) * CELL_M
            # The draws are taken for every cell, whether or not a fleck is placed, so a change of density moves no other fleck.
            rolls = [rng.random() for _ in range(12)]
            for kind, p in ((0, soil_p), (1, tuft_p)):
                a = rolls[kind * 6: kind * 6 + 6]
                if a[0] >= min(1.0, max(0.0, p(cx, cy))):
                    continue
                r = RADIUS_M[0] + (RADIUS_M[1] - RADIUS_M[0]) * a[1]
                x = cx + (a[2] - 0.5) * CELL_M * 0.9
                y = cy + (a[3] - 0.5) * CELL_M * 0.9
                if not (x0 + MARGIN_M <= x <= x1 - MARGIN_M and y0 + MARGIN_M <= y <= y1 - MARGIN_M):
                    continue
                out.append((kind, x, y, r, r * (ASPECT[0] + (ASPECT[1] - ASPECT[0]) * a[5]),
                            a[4] * math.pi))
    return out


def field(extent, px_per_m, soil_p, tuft_p):
    """(width, height, rgba) as the module text says: rgba is a flat list of floats, 4 to a pixel, row-major from the top."""
    x0, y0, x1, y1, w, h = check_extent(extent, px_per_m)
    chans = [[0.0] * (w * h), [0.0] * (w * h)]
    for kind, x, y, a, b, angle in flecks((x0, y0, x1, y1), soil_p, tuft_p):
        ca, sa = math.cos(angle), math.sin(angle)
        reach = a * px_per_m
        px, py = (x - x0) * px_per_m, (y1 - y) * px_per_m
        for row in range(max(0, int(py - reach)), min(h, int(py + reach) + 2)):
            for col in range(max(0, int(px - reach)), min(w, int(px + reach) + 2)):
                dx, dy = (col + 0.5 - px) / px_per_m, -(row + 0.5 - py) / px_per_m
                u, v = (dx * ca + dy * sa) / a, (-dx * sa + dy * ca) / b
                d = math.hypot(u, v)
                if d < 1.0:
                    k = row * w + col
                    chans[kind][k] = max(chans[kind][k], 1.0 - smooth(EDGE[0], EDGE[1], d))
    rgba = [0.0] * (w * h * 4)
    rgba[0::4] = chans[0]
    rgba[1::4] = chans[1]
    rgba[3::4] = [1.0] * (w * h)
    return w, h, rgba
