"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""

# The scene's one sun (#733, lead ruling). The target's shadow lines put the sun to the east-north-east (yaw 151.8, tools/unreal/town_edge_sun.py), but its
# camera-facing walls and roof planes are lit, which that sun cannot do: the picture does not agree with itself. The scene keeps ONE physically consistent
# sun, with the pitch from the shadow lengths and the yaw chosen to light the faces the target shows lit (they face the camera, south-south-east, so the
# light travels north-west-ward: yaw -125). Known departure from the target: its shadows fall towards the west-south-west (azimuth 242 degrees), ours towards
# the north-north-west (azimuth 325), 83 degrees apart.
SUN = {"yaw": -125.0, "pitch": -27.0, "lux": 40000.0, "measured_yaw": 151.8}
# The rest of the rig (#735), one set of numbers: run_town_edge.ps1 and run_town_edge_frametime.ps1 repeat them as parameter defaults, and test_town_edge_plan.py
# reads those scripts and fails if they drift from this table.
LIGHT = {"ev": 13.25, "angle": 6.0, "sky": 8.0}

GROUND_MATERIALS = frozenset({"cobble", "paint", "yard_concrete", "garden", "field", "tree_belt", "garden_roofs"})
AVENUE_MATERIALS = frozenset({"asphalt", "tram", "walk"})

# Leaf palettes for tree groups (sRGB), by tone: the keys are the tones a plan's canopy group may name.
PALETTES = {"scrub": [(120, 98, 52), (150, 120, 56), (100, 92, 54), (172, 138, 60)], "mixed": [(176, 134, 48), (96, 104, 56), (150, 70, 40), (196, 160, 52), (70, 86, 48)],
            "ochre": [(176, 134, 48), (196, 160, 52), (150, 100, 40)], "far": [(96, 96, 70)]}


# Keys every builder reads without a default (#735, review of #734): a plan that lacks one fails at load with the object's id, not half way through the level.
REQUIRED_KEYS = {"*": ("id", "kind", "tier"), "building": ("quad_world",), "ground": ("world", "material"), "canopy_group": ("world", "tone"), "mass": ("world",), "tree": ("base_world",)}
TIERS = ("near", "mid", "far")


def check_plan_keys(objects):
    """Raise ValueError naming the object and the key when a plan object lacks a required key (or has a tier that is not near, mid or far)."""
    for o in objects:
        if not isinstance(o, dict):
            raise ValueError(f"plan object {o!r} is not a dict")
        name = o.get("id", "?")
        for key in REQUIRED_KEYS["*"] + REQUIRED_KEYS.get(o.get("kind"), ()):
            if key not in o:
                raise ValueError(f"plan object {name} ({o.get('kind', '?')}) has no '{key}'")
        if o["tier"] not in TIERS:
            raise ValueError(f"plan object {name}: tier '{o['tier']}' is not one of {TIERS}")
