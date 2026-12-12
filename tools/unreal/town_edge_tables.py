"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""

# The scene's one sun. #733 turned it to light the camera-facing faces (yaw -125), 83 degrees from the target's own shadows; with it every face the match camera
# sees is lit, so the lit gable : shaded front of a plaster house measured 1.60 on the sheet houses (target 3.9 to 4.6). #748 sets the yaw to the direction measured in
# the target's shadows (tools/unreal/town_edge_sun.py: yaw 151.8, shadows fall west-south-west, azimuth 242 degrees): that one change took the same ratio to 16.1.
# The pitch is the shadow lengths' (27 degrees). Lux 59,000 and sky light multiplier 18 are round 4 of the ratio tuning (D:/Contention/work/748/light_ratios.txt): the
# sky light is a capture of the sky atmosphere, which scales with the sun, so the lit-to-shaded ratio follows the multiplier and the level of light follows the lux.
# 1.0 is the physical sky; the target's shaded faces need about 18 times that.
SUN = {"yaw": 151.8, "pitch": -27.0, "lux": 59000.0, "measured_yaw": 151.8}
# The rest of the rig (#735, #748), one set of numbers. The level's saved rig (setup_town_edge.py), every capture script (they call town_edge_rig.py for the
# `Contention.LightRig` line) and the card meter read this table and nothing else. Keys are the console command's own (ContentionLightRig.cpp).
LIGHT = {"ev": 14.1, "angle": 6.0, "sky": 18.0, "fog": 0.03, "tintg": 0.96, "tintb": 0.88, "fogr": 1.0, "fogg": 0.97, "fogb": 0.92, "aerial": 2.0}
# Where the grey-card sets stand (#748): sim metres (x east, y north), open ground with no shadow of a building or tree on the six-card row under the scene's sun (the lawn between the houses and the avenue). Chosen for the sun of the rig below: a new sun direction needs new places.
CARD_PLACES = [(18.0, 36.0), (28.0, 38.0), (40.0, 32.0)]


def rig_command(overrides=None):
    """The `Contention.LightRig lowsun ...` console line for the scene: SUN and LIGHT, with `overrides` (a dict of key: number) replacing keys (tuning runs)."""
    values = {"sun": SUN["lux"], "pitch": SUN["pitch"], "yaw": SUN["yaw"]}
    values.update(LIGHT)
    values.update(overrides or {})
    return "Contention.LightRig lowsun " + " ".join(f"{k}={float(v):g}" for k, v in values.items())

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
