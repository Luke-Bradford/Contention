"""Where the look-dev street's smoke stands and how each column looks (#605). Plain Python (no unreal import), with tests
(test_street_plume_plan.py); street_plume.py puts it on the level as AContentionSmokePlume actors.

Positions are sim metres (x east, y north). `props` are the actor's UPROPERTY names (ContentionSmokePlume.h), in the units
the header gives (metres, seconds, degrees).
"""
import math

# The properties a plume may set: the actor's own, so a typo stops the plan before anything is spawned.
PROPS = ("height_m", "drift_m", "wind_yaw_deg", "base_radius_m", "top_radius_m", "life_s", "puff_count", "opacity", "raggedness", "seed")
REQUIRED = ("height_m", "drift_m", "base_radius_m", "top_radius_m", "life_s", "puff_count")
# The actor clamps puff_count to 1..400 and opacity to 0..1 (ContentionSmokePlume.h); the plan stays inside.
MAX_PUFFS = 400
STREET_HALF_M = 500.0   # beyond this a position is a typo, not a place

# Wind goes east and a little away from the camera (yaw is anticlockwise from +X in the world, whose +Y is south).
WIND_YAW_DEG = -10.0
# (label, x, y, props). The main plume's burning point is far down the street, behind the far block (46, 168) and toward
# the horizon (#606: the concept's is a thin ragged ribbon a long way off, not a column behind the near block); the
# smoulders stand on the burnt saloon in the road and on the rubble at the torn corner of the block.
PLUMES = (
    ("Plume_main", 8.0, 232.0,
     {"height_m": 60.0, "drift_m": 50.0, "wind_yaw_deg": WIND_YAW_DEG, "base_radius_m": 1.6, "top_radius_m": 6.5,
      "life_s": 34.0, "puff_count": 80, "opacity": 0.8, "raggedness": 0.75, "seed": 6061}),
    ("Plume_car", 1.9, 47.0,
     {"height_m": 12.0, "drift_m": 8.0, "wind_yaw_deg": WIND_YAW_DEG, "base_radius_m": 0.8, "top_radius_m": 2.6,
      "life_s": 9.0, "puff_count": 22, "opacity": 0.6, "seed": 6051}),
    ("Plume_corner", -23.0, 70.0,
     {"height_m": 16.0, "drift_m": 10.0, "wind_yaw_deg": WIND_YAW_DEG, "base_radius_m": 1.2, "top_radius_m": 3.4,
      "life_s": 11.0, "puff_count": 26, "opacity": 0.6, "seed": 6052}),
)


def _finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def problems(plumes=PLUMES):
    """What is wrong with a plan, as strings: nothing in the level is touched to find out."""
    out = []
    seen = set()
    for label, x, y, props in plumes:
        if label in seen:
            out.append(f"{label}: placed twice")
        seen.add(label)
        if not (_finite(x) and _finite(y) and abs(x) <= STREET_HALF_M and abs(y) <= STREET_HALF_M):
            out.append(f"{label}: ({x}, {y}) is not a place on the street")
        out += [f"{label}: unknown property {k!r}" for k in props if k not in PROPS]
        out += [f"{label}: no {k}" for k in REQUIRED if k not in props]
        out += [f"{label}: {k} = {v!r} is not a finite number" for k, v in props.items() if not _finite(v)]
        for k in ("height_m", "base_radius_m", "top_radius_m", "life_s"):
            if _finite(props.get(k)) and props[k] <= 0:
                out.append(f"{label}: {k} must be positive")
        if _finite(props.get("puff_count")) and not 1 <= props["puff_count"] <= MAX_PUFFS:
            out.append(f"{label}: puff_count must be 1 to {MAX_PUFFS}")
        if _finite(props.get("opacity")) and not 0.0 <= props["opacity"] <= 1.0:
            out.append(f"{label}: opacity must be 0 to 1")
        if _finite(props.get("raggedness")) and not 0.0 <= props["raggedness"] <= 1.0:
            out.append(f"{label}: raggedness must be 0 to 1")
    return out
