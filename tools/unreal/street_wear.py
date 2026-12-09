"""Where the look-dev street's ground is worn (#462): the distance from a point of the yards to the nearest hard
surface (road or pavement) and to the nearest trodden path. street_ground.py turns the two distances into dirt, gravel
and wetness in the ground material; setup_street_map.py keeps trees off the paths with the same numbers.
Plain Python, no Unreal, so the rules have tests (test_street_wear.py).

Everything is in metres on the street's own axes: x east, y north (the level's world Y runs south, so the material
flips it: see hlsl()).

  hard surfaces  rectangles (x0, y0, x1, y1): the road with its pavements, the side street
  paths          polylines (half width, [(x, y), ...]): the lines people walk across the yards, to a door, through
                 the gap in the yard wall

The distances are computed twice from one list: here (hard_distance, path_distance: for the tests and for tree
placement) and in the material (hlsl: the same formulas, written out per rectangle and per segment).
"""
import math

MAX_SEGMENTS = 48        # each one is a few instructions per ground pixel
MAX_RECTS = 8
MAX_COORD_M = 2000.0     # the level's ground is 700 m across
MAX_HALF_WIDTH_M = 5.0
FAR_M = 1.0e6            # "no path anywhere near"


class WearError(ValueError):
    """The layout handed to this module is not one a material can be built from."""


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise WearError(f"{what}: {value!r} is not a finite number")
    if abs(value) > MAX_COORD_M:
        raise WearError(f"{what}: {value!r} is beyond {MAX_COORD_M:g} m")
    return float(value)


def check_rects(rects):
    """The hard surfaces as a list of (x0, y0, x1, y1) floats, or WearError."""
    if not 1 <= len(rects) <= MAX_RECTS:
        raise WearError(f"{len(rects)} hard surfaces: expected 1 to {MAX_RECTS}")
    out = []
    for i, rect in enumerate(rects):
        if len(rect) != 4:
            raise WearError(f"hard surface {i}: expected (x0, y0, x1, y1), got {rect!r}")
        x0, y0, x1, y1 = (_number(v, f"hard surface {i}") for v in rect)
        if x1 <= x0 or y1 <= y0:
            raise WearError(f"hard surface {i}: {rect!r} has no area (x0 < x1 and y0 < y1)")
        out.append((x0, y0, x1, y1))
    return out


def segments(paths):
    """The paths' segments as a list of (x0, y0, x1, y1, half width), or WearError."""
    out = []
    for i, path in enumerate(paths):
        if len(path) != 2:
            raise WearError(f"path {i}: expected (half width, points), got {path!r}")
        half, points = path
        half = _number(half, f"path {i} half width")
        if not 0.0 < half <= MAX_HALF_WIDTH_M:
            raise WearError(f"path {i}: half width {half:g} m is not within 0..{MAX_HALF_WIDTH_M:g}")
        if len(points) < 2:
            raise WearError(f"path {i}: needs at least two points")
        checked = []
        for point in points:
            if len(point) != 2:
                raise WearError(f"path {i}: point {point!r} is not (x, y)")
            checked.append((_number(point[0], f"path {i}"), _number(point[1], f"path {i}")))
        for (x0, y0), (x1, y1) in zip(checked, checked[1:]):
            if (x0, y0) == (x1, y1):
                raise WearError(f"path {i}: two points in a row at ({x0:g}, {y0:g})")
            out.append((x0, y0, x1, y1, half))
    if len(out) > MAX_SEGMENTS:
        raise WearError(f"{len(out)} path segments: at most {MAX_SEGMENTS}")
    return out


def hard_distance(x, y, rects):
    """Metres from (x, y) to the nearest hard surface: negative inside one (the depth in from its edge)."""
    best = FAR_M
    for x0, y0, x1, y1 in rects:
        qx = abs(x - (x0 + x1) / 2) - (x1 - x0) / 2
        qy = abs(y - (y0 + y1) / 2) - (y1 - y0) / 2
        best = min(best, math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0))
    return best


def path_distance(x, y, segs):
    """Metres from (x, y) to the nearest path's edge: negative on a path; FAR_M when there are no paths."""
    best = FAR_M
    for x0, y0, x1, y1, half in segs:
        bx, by = x1 - x0, y1 - y0
        h = max(0.0, min(1.0, ((x - x0) * bx + (y - y0) * by) / (bx * bx + by * by)))
        best = min(best, math.hypot(x - x0 - bx * h, y - y0 - by * h) - half)
    return best


def world_cm(x, y):
    """The level's world X and Y, in centimetres, of a point of the street (metres, y north): world Y runs south.
    setup_street_map.py stands its trees with this, and hlsl() undoes it, so a path lies where the trees keep off."""
    return x * 100.0, -y * 100.0


def hlsl(rects, segs, warp_m):
    """The body of a material Custom node that returns float2(hard_distance, path_distance) in metres.
    Its inputs: WX, WY (world position, centimetres) and Warp (float2, each component -0.5..0.5: the paths are
    looked up Warp * warp_m metres off, so up to half of warp_m each way, and wander; the kerb lines stay straight).
    rects and segs are check_rects() and segments() results."""
    warp_m = _number(warp_m, "warp")
    lines = ["float2 p = float2(WX, -WY) * 0.01;",   # world_cm() undone
             f"float hard = {FAR_M:.1f};"]
    for x0, y0, x1, y1 in rects:
        lines.append(f"{{ float2 q = abs(p - float2({(x0 + x1) / 2:.3f}, {(y0 + y1) / 2:.3f}))"
                     f" - float2({(x1 - x0) / 2:.3f}, {(y1 - y0) / 2:.3f});"
                     " hard = min(hard, length(max(q, 0.0)) + min(max(q.x, q.y), 0.0)); }")
    lines += [f"float2 w = p + Warp * {warp_m:.3f};", f"float path = {FAR_M:.1f};"]
    for x0, y0, x1, y1, half in segs:
        bx, by = x1 - x0, y1 - y0
        lines.append(f"{{ float2 a = w - float2({x0:.3f}, {y0:.3f}); float2 b = float2({bx:.3f}, {by:.3f});"
                     f" float h = saturate(dot(a, b) / {bx * bx + by * by:.4f});"
                     f" path = min(path, length(a - b * h) - {half:.3f}); }}")
    lines.append("return float2(hard, path);")
    return "\n".join(lines)
