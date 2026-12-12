"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""
import os

# The scene's light: one table per arm, one selected by ACTIVE (the environment variable TOWN_EDGE_ARM overrides it for a capture or a tuning run). The level, every capture
# script (they call town_edge_rig.py for the `Contention.LightRig` line) and the card meter read SUN, LIGHT and SKY below and nothing else. Keys are the console command's own
# (ContentionLightRig.cpp). The sun direction is the same in every arm: yaw 151.8 is the azimuth measured in the target's shadows (tools/unreal/town_edge_sun.py; #733's -125 was
# 83 degrees off and lit every camera-facing face), pitch 27 degrees the shadow lengths'.
#
# "748": what the level carries (#748): a clear sky scaled 18 times (sky light multiplier 18, tint 1 / .96 / .88, fog 0.03 with a hand colour, aerial perspective 2), sun 59,000 lux.
#   Sun-facing : away-facing card 2.74 (#748's cards.txt); the lead ruled the 18 times sky out in #754 (blue shade, washed frame).
# "haze" (#754 arm A): the sky light multiplier is 1.0, the physical sky; the sun is the atmosphere's: 127,500 lux is the illuminance above the atmosphere (solar constant x luminous
#   efficacy [doc]), its colour and strength at the ground the sky atmosphere's own transmittance at 27 degrees, no tint on the light. Haze: aerosol (Mie) scattering 0.53 and
#   absorption 0.059 per km, the engine's own units (its clear-air defaults are 0.003996 and 0.000444: single-scattering albedo 0.9 kept), a horizontal visibility of about 6.5 km
#   by Koschmieder (V = 3.912 / extinction, aerosol 0.59 + air 0.012 per km; the visibility was chosen, not measured). Anisotropy 0.7 (a hazy sky scatters less forward than clean
#   air's 0.8 [practice]). Height fog 0.0059 is that aerosol's ground extinction in the fog's own units (extinction per km = density x 100 [disk: FogDensity / 1000 per cm]), its
#   inscattering black so the atmosphere colours it (the frames show the fog coloured by the atmosphere). Aerial perspective scale 1, sky tint white. EV100 11.9 is the
#   incident-meter exposure for this light (the haze takes about three quarters of the clear sky's light; the up-facing 18 % card reads the same 0.20 as #748's at 14.1).
#   Gates (#754): sun-facing : away-facing 3.80, B/R 0.952 pass; tiers and the blind judge fail (the judge ranked it last of three for light).
# "hdri" (#754 arm B): a CC0 HDRI (Poly Haven kloofendal_28d_misty, sun 28.5 degrees), turned so its sun sits on the sun direction (town_edge_hdri.py --turn 25.72: the engine's long-lat
#   map azimuth = file azimuth + 90 degrees, measured with the probe sphere), the sun and its aureole to 12 degrees taken out, the sky scaled by 4760 so its horizontal irradiance
#   matches arm A's metered up-facing card, a directional sun of 5,000 lux (round 1: 10,130 lux carried what the removed aureole did: ratio 5.52), the atmosphere left clear.
#   Gates: ratio 4.80 pass; B/R 1.243 and the tiers fail. The asset /Game/Lighting/TownEdgeSkyB2 is made by import_town_edge_sky.py from town_edge_hdri.py's output (not in git).
ARMS = {
    "748": {"sun": {"yaw": 151.8, "pitch": -27.0, "lux": 59000.0, "measured_yaw": 151.8}, "sky": {"cubemap": None},
            "light": {"ev": 14.1, "angle": 6.0, "sky": 18.0, "fog": 0.03, "tintg": 0.96, "tintb": 0.88, "fogr": 1.0, "fogg": 0.97, "fogb": 0.92, "aerial": 2.0}},
    "haze": {"sun": {"yaw": 151.8, "pitch": -27.0, "lux": 127500.0, "measured_yaw": 151.8}, "sky": {"cubemap": None},
             "light": {"ev": 11.9, "angle": 6.0, "sky": 1.0, "fog": 0.0059, "tintg": 1.0, "tintb": 1.0, "fogr": 0.0, "fogg": 0.0, "fogb": 0.0, "aerial": 1.0,
                       "mie": 0.53, "mieabs": 0.059, "mieaniso": 0.7}},
    "hdri": {"sun": {"yaw": 151.8, "pitch": -27.0, "lux": 5000.0, "measured_yaw": 151.8}, "sky": {"cubemap": "/Game/Lighting/TownEdgeSkyB2", "angle": 0.0},
             "light": {"ev": 11.9, "angle": 6.0, "sky": 1.0, "fog": 0.0059, "tintg": 1.0, "tintb": 1.0, "fogr": 0.0, "fogg": 0.0, "fogb": 0.0, "aerial": 1.0}},
}
ACTIVE = os.environ.get("TOWN_EDGE_ARM", "748")
if ACTIVE not in ARMS:
    raise ValueError(f"TOWN_EDGE_ARM '{ACTIVE}' is not one of {sorted(ARMS)}")
SUN = ARMS[ACTIVE]["sun"]
LIGHT = ARMS[ACTIVE]["light"]
SKY = ARMS[ACTIVE]["sky"]      # the sky light's source (set by apply_town_edge_light.py; the rig line cannot say it): None = a live capture of the sky atmosphere, or a cubemap asset and its angle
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
