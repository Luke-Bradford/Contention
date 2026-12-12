"""The material and tone names the TownEdge builder (setup_town_edge.py) can colour: one table, read by the builder and by the plan test
(test_town_edge_plan.py), so the two cannot drift apart (#731, review of #730). Pure Python: no engine, no numpy."""

# The scene's one sun and its sky, arm A of #754 (a hazy low autumn sun from the atmosphere itself). The direction is #748's: yaw 151.8 is the azimuth measured in the
# target's shadows (tools/unreal/town_edge_sun.py; #733's -125 was 83 degrees off and lit every camera-facing face), pitch 27 degrees the shadow lengths'. #748's sky light
# multiplier of 18 (a clear sky scaled up: blue shade, washed frame) is gone: the sky light multiplier is 1.0, the physical sky, and stays there.
# The sun is the atmosphere's: 127,500 lux is the illuminance above the atmosphere (solar constant x luminous efficacy [doc]); its colour and strength at the ground are the
# sky atmosphere's own transmittance at 27 degrees, with no tint on the light.
SUN = {"yaw": 151.8, "pitch": -27.0, "lux": 127500.0, "measured_yaw": 151.8}
# The rest of the rig (#735, #748, #754), one set of numbers. The level's saved rig (setup_town_edge.py, apply_town_edge_light.py), every capture script (they call
# town_edge_rig.py for the `Contention.LightRig` line) and the card meter read this table and nothing else. Keys are the console command's own (ContentionLightRig.cpp).
# Haze: aerosol (Mie) scattering 0.53 and absorption 0.059 per km, the engine's own units (its clear-air defaults are 0.003996 and 0.000444, single-scattering albedo 0.9
# kept): a horizontal visibility of about 6.5 km by Koschmieder (V = 3.912 / extinction, aerosol 0.59 + air 0.012 per km). Anisotropy 0.7 (a hazy sky scatters less
# forward than clean air's 0.8 [practice]). Height fog 0.0059 is the same aerosol's ground extinction in the fog's own units (extinction per km = density x 100 [disk:
# FogDensity / 1000 per cm]), its inscattering black so the atmosphere colours it (the match frame shows the fog coloured by the atmosphere with black inscattering, so the sky-affects-height-fog support is on in this project). Aerial perspective
# distance scale 1: no hand lever. Sky tint white. EV100 11.9 is the incident-meter exposure for this light: the haze takes about three quarters of #748's clear-sky light,
# and the up-facing 18 % card reads the same 0.20 at 11.9 as it did at 14.1 in #748 (a fixed exposure, no compensation in the volume).
LIGHT = {"ev": 11.9, "angle": 6.0, "sky": 1.0, "fog": 0.0059, "tintg": 1.0, "tintb": 1.0, "fogr": 0.0, "fogg": 0.0, "fogb": 0.0, "aerial": 1.0,
         "mie": 0.53, "mieabs": 0.059, "mieaniso": 0.7}
# The sky light's source (#754, set by apply_town_edge_light.py; the rig line cannot say it): None = a live capture of the sky atmosphere, or a cubemap asset and its angle.
SKY = {"cubemap": None}
# Arm B of #754, kept for the record and not applied: a CC0 HDRI (Poly Haven kloofendal_28d_misty, sun 28.5 degrees, turned so its sun sits on SUN's direction: turn 25.72 degrees
# in town_edge_hdri.py, the engine's long-lat map azimuth = file azimuth + 90 degrees, measured with the probe sphere), the sun and its aureole to 12 degrees taken out, the
# sky scaled by 4760 so its horizontal irradiance matches arm A's metered up-facing card, a directional sun of 5,000 lux (round 2: 10,130 lux carried what the removed
# aureole did, and measured sun-facing : away-facing 5.5), the atmosphere left clear. Gates, tiers and the judge: D:/Contention/work/754.
ARM_B = {"sun_lux": 5000.0, "sky": {"cubemap": "/Game/Lighting/TownEdgeSkyB2", "angle": 0.0}, "hdri_turn": 25.72, "hdri_scale": 4760.0, "hdri_sun_radius": 12.0,
         "light": {"ev": 11.9, "angle": 6.0, "sky": 1.0, "fog": 0.0059, "tintg": 1.0, "tintb": 1.0, "fogr": 0.0, "fogg": 0.0, "fogb": 0.0, "aerial": 1.0}}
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
