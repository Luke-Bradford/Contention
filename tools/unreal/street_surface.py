"""Two rules of the look-dev street's ground materials (#462) that street_ground.py writes into Custom (HLSL) nodes:

  a second read of a scan   a tiling scan shows its repeat from the RTS camera as a grid of cells. The material reads
                            it twice, the second time larger, turned off the world's axes and shifted, and shows one
                            read or the other in patches set by slow noise: no repeat runs on across a yard.
  where water lies on the   mostly in the gutters (a band inside each kerb), a little in the wheel ruts, rarely on
  road                      the open road; a pool has a damp, darker margin, so it has no outline.

Plain Python, no Unreal: each rule is here once as a function (for the tests, test_street_surface.py) and once as
the HLSL text the material gets; the tests run the text and compare. Lengths are metres, angles degrees.
"""
import math

MAX_TILE_M = 500.0       # the level's ground is 700 m across: a larger repeat is no repeat
GUTTER_M = (1.5, 0.3)    # the gutter band: from this far inside the kerb to this far inside it (full from there)
KERB_FADE_M = (0.05, 0.1)   # ... and out again from this far inside the kerb to this far beyond it


class SurfaceError(ValueError):
    """The look constants handed to this module are not ones a material can be built from."""


def _number(value, what, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise SurfaceError(f"{what}: {value!r} is not a finite number")
    if not low <= value <= high:
        raise SurfaceError(f"{what}: {value!r} is not within {low:g}..{high:g}")
    return float(value)


def _ramp(pair, what, low=0.0, high=1.0):
    if len(pair) != 2:
        raise SurfaceError(f"{what}: expected (from, to), got {pair!r}")
    a, b = _number(pair[0], what, low, high), _number(pair[1], what, low, high)
    if b <= a:
        raise SurfaceError(f"{what}: {pair!r} does not rise (a smoothstep needs from < to)")
    return a, b


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


# --- a second read of a scan ---------------------------------------------------------------------------------------

def check_second(first_tile_m, second):
    """second: {"tile": metres per repeat, "turn": degrees, "offset": (u, v) in repeats, "edge": (from, to),
    "weights": (slow, quick)}. Returns it with floats, or SurfaceError. The second read has to differ from the
    first: a tile at least a fifth larger or smaller, and a turn that is not a multiple of 90 degrees (a square
    grid turned by 90 lies on itself)."""
    tile = _number(second["tile"], "second read tile", 0.1, MAX_TILE_M)
    first = _number(first_tile_m, "first read tile", 0.1, MAX_TILE_M)
    if 1.0 / 1.2 < tile / first < 1.2:
        raise SurfaceError(f"second read tile {tile:g} m is within a fifth of the first ({first:g} m): the two "
                           "repeats would beat into a slow pattern")
    turn = _number(second["turn"], "second read turn", -180.0, 180.0)
    off_axis = abs((turn + 45.0) % 90.0 - 45.0)   # degrees to the nearest multiple of 90
    if off_axis < 10.0:
        raise SurfaceError(f"second read turn {turn:g} is within 10 degrees of a multiple of 90: its grid would "
                           "lie along the first one's")
    if len(second["offset"]) != 2:
        raise SurfaceError(f"second read offset: expected (u, v), got {second['offset']!r}")
    offset = tuple(_number(v, "second read offset", 0.0, 1.0) for v in second["offset"])
    if len(second["weights"]) != 2:
        raise SurfaceError(f"second read weights: expected (slow, quick), got {second['weights']!r}")
    weights = tuple(_number(v, "second read weights", 0.0, 1.0) for v in second["weights"])
    if abs(sum(weights) - 1.0) > 1e-6:
        raise SurfaceError(f"second read weights {weights!r} do not add up to 1")
    return {"tile": tile, "turn": turn, "offset": offset, "edge": _ramp(second["edge"], "second read edge"),
            "weights": weights}


def turned(x, y, turn_deg):
    """(x, y) turned by turn_deg: what turn_hlsl() does to a UV."""
    c, s = math.cos(math.radians(turn_deg)), math.sin(math.radians(turn_deg))
    return x * c - y * s, x * s + y * c


def turn_hlsl(turn_deg):
    """Body of a Custom node (input P, float2) that returns P turned by turn_deg."""
    c, s = math.cos(math.radians(turn_deg)), math.sin(math.radians(turn_deg))
    return f"return float2(P.x * {c:.6f} - P.y * {s:.6f}, P.x * {s:.6f} + P.y * {c:.6f});"


def second_share(slow, quick, second):
    """How much of the second read shows, 0..1, where the slow field reads `slow` and the quick one `quick`
    (each 0..1). second: a check_second() result."""
    w_slow, w_quick = second["weights"]
    return smoothstep(second["edge"][0], second["edge"][1], slow * w_slow + quick * w_quick)


def second_share_hlsl(second):
    """Body of a Custom node (inputs Slow, Quick: floats) that returns second_share()."""
    w_slow, w_quick = second["weights"]
    return (f"return smoothstep({second['edge'][0]:.4f}, {second['edge'][1]:.4f},"
            f" Slow * {w_slow:.4f} + Quick * {w_quick:.4f});")


# --- where water lies on the road ----------------------------------------------------------------------------------

def check_road_water(road, half_width):
    """The keys of street_ground.ROAD that road_water() reads, and "puddle_dull" (the share of a pool at which
    its specular is down: the road material divides by it), checked; returns (road, half_width) as given.
    The road has to be wide enough for both gutter bands, and the damp margin has to start below the pool."""
    half_width = _number(half_width, "road half width", 2.0 * GUTTER_M[0], 50.0)
    pool = _ramp(road["puddle"], "puddle")
    margin = _number(road["damp_margin"], "damp_margin", 0.01, 0.5)
    if pool[0] - margin <= 0.0:
        raise SurfaceError(f"damp_margin {margin:g} reaches below the field's zero (puddle starts at {pool[0]:g})")
    _number(road["gutter"], "gutter", 0.0, 1.0)
    _number(road["puddle_dull"], "puddle_dull", 0.05, 1.0)   # the material divides by it
    _number(road["ragged"], "ragged", 0.0, 0.5)
    ruts = road["ruts"]
    _number(ruts["add"], "ruts add", 0.0, 1.0)
    _number(ruts["half"], "ruts half", 0.05, 2.0)
    if len(ruts["at"]) != 2:
        raise SurfaceError(f"ruts at: expected two distances, got {ruts['at']!r}")
    for at in ruts["at"]:
        _number(at, "ruts at", 0.0, half_width)
    return road, half_width


def gutter_band(ax, half_width):
    """0..1: how far a point `ax` metres from the centre line is in the gutter (the band inside the kerb)."""
    return (smoothstep(half_width - GUTTER_M[0], half_width - GUTTER_M[1], ax)
            * (1.0 - smoothstep(half_width - KERB_FADE_M[0], half_width + KERB_FADE_M[1], ax)))


def road_water(ax, field, field2, detail, road, half_width):
    """(pool, damp), each 0..1, at `ax` metres from the street's centre line, where the two slow fields read
    field and field2 and the quick one detail (each 0..1). pool: standing water. damp: the darker margin, which
    starts `damp_margin` below the pool's own threshold and is full where the pool is. road: street_ground.ROAD."""
    ruts = road["ruts"]
    rut = max(1.0 - abs(ax - ruts["at"][0]) / ruts["half"], 1.0 - abs(ax - ruts["at"][1]) / ruts["half"])
    water = ((field + field2) * 0.5 + (detail - 0.5) * road["ragged"] + gutter_band(ax, half_width) * road["gutter"]
             + max(0.0, min(1.0, rut)) * ruts["add"])
    low, high = road["puddle"]
    return smoothstep(low, high, water), smoothstep(low - road["damp_margin"], high, water)


def road_water_hlsl(road, half_width):
    """Body of a Custom node that returns float2(pool, damp): road_water(). Inputs: WX (world X, centimetres: the
    street's centre line is world X = 0), Field, Field2, Detail (floats)."""
    ruts = road["ruts"]
    low, high = road["puddle"]
    return "\n".join([
        "float ax = abs(WX) * 0.01;",
        f"float gutter = smoothstep({half_width - GUTTER_M[0]:.3f}, {half_width - GUTTER_M[1]:.3f}, ax)"
        f" * (1.0 - smoothstep({half_width - KERB_FADE_M[0]:.3f}, {half_width + KERB_FADE_M[1]:.3f}, ax));",
        f"float rut = max(1.0 - abs(ax - {ruts['at'][0]:.3f}) / {ruts['half']:.3f},"
        f" 1.0 - abs(ax - {ruts['at'][1]:.3f}) / {ruts['half']:.3f});",
        f"float water = (Field + Field2) * 0.5 + (Detail - 0.5) * {road['ragged']:.4f}"
        f" + gutter * {road['gutter']:.4f} + saturate(rut) * {ruts['add']:.4f};",
        f"return float2(smoothstep({low:.4f}, {high:.4f}, water),"
        f" smoothstep({low - road['damp_margin']:.4f}, {high:.4f}, water));"])
