"""Level helpers shared by the scripts that build a level (setup_battle_map.py, setup_lookdev_map.py): an emptied
level to fill, and the overcast lighting rig (#221) from a table of look constants, so every level is lit by one piece
of code and a look-dev level shows a model as the battle map would.

Imported by scripts run with UnrealEditor-Cmd.exe -run=pythonscript (they add this folder to sys.path); nothing runs
on import.
"""
import unreal

import level_rules

eal = unreal.EditorAssetLibrary

# The overcast look of the battle map (#221), and of every level lit like it.
OVERCAST = {
    # Overcast (#222 review of #221: shadows read as hard sun): a weak sun with a very wide source, so shadows are only
    # soft darkening near what casts them; the sky light carries the scene.
    "sun_pitch": -40.0, "sun_yaw": 145.0, "sun_lux": 1.0, "sun_source_angle": 60.0,
    # Slightly warm. Until #485 this read (0.92, 0.95, 1.0), "slightly cool", and was applied with red and blue
    # swapped, so warm is what every level of the rig has always shown and what its grade was set under; the table
    # now says what is applied. It is more than the sun's own light: the sun colours the atmosphere, and the sky
    # light captures that (on the street, the cool colour moved the whole frame's red-blue balance by 0.03).
    "sun_colour": (1.0, 0.95, 0.92),
    "sun_shadow_amount": 0.4,
    "sky_light_intensity": 2.6,
    "fog_density": 0.008, "fog_falloff": 0.15, "fog_inscatter": (0.50, 0.55, 0.62),
    "fog_start_cm": 2000.0, "volumetric_fog_extinction": 0.6,
    "cloud_layer_bottom_km": 1.2, "cloud_layer_height_km": 4.0,
    "exposure_bias": 0.0, "exposure_min_ev": -4.0, "exposure_max_ev": 16.0,
    "saturation": 0.82, "contrast": 1.04, "gain": (0.97, 0.99, 1.03), "vignette": 0.3, "bloom": 0.15,
}
# Optional keys of a look table (a level that leaves one out is lit exactly as before it existed):
#   "clouds": False                 no volumetric cloud layer (a level that draws its own sky, #462)
#   "sky_light_colour": (r, g, b)   tint of the sky light (white when left out)
#   "aerial_perspective_scale"      SkyAtmosphere aerial perspective distance scale (1 when left out): the blue-white
#                                   in-scatter the atmosphere adds over kilometres of view
#   "fog_cutoff_m"                  no height fog on anything farther than this (a sky dome that has its haze painted
#                                   in; no cutoff when left out)
#   "fog2_density", "fog2_falloff", "fog2_height_m"
#                                   a second height-fog layer (the engine's second fog data): with the first layer a
#                                   thin deep haze and this one a dense low mist, depth reads in two steps
#   "exposure_fixed"                no auto exposure: one fixed exposure for every camera, this many stops from the
#                                   engine's manual exposure with the physical camera off (a number to set against
#                                   measurement, tied to the level's light levels). For a level whose light never
#                                   changes. exposure_bias and the EV limits are then not written to the volume at
#                                   all (level_rules.exposure).
#   "film_toe"                      the tone curve's toe (engine default 0.55): lower lifts the darkest tones


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
    return unreal.EditorLevelLibrary.spawn_actor_from_class(
        cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))


def setp(obj, **props):
    for k, v in props.items():
        obj.set_editor_property(k, v)


def colour(rgb):
    """A light's colour from (r, g, b) in 0..1. Always by keyword: unreal.Color's positional order is b, g, r, a,
    which is how the sun's red and blue were once swapped (#485)."""
    return unreal.Color(a=255, **level_rules.colour_bytes(rgb))


def belongs_to_the_level(actor):
    """True for the two actors an emptied level keeps: its world settings and its default builder brush. The brush
    is matched by its exact class: every volume (a post-process volume among them) is a subclass of Brush, and
    sparing those left one more unbound post-process volume in the level on every rebuild (#507)."""
    # World settings by isinstance: a project may subclass them. The brush must be the engine's own class (identity,
    # so no other class that happens to be called Brush passes) and pass the tested rule of level_rules.
    return isinstance(actor, unreal.WorldSettings) or (
        type(actor) is unreal.Brush and level_rules.kept_when_emptied(type(actor).__name__))


def open_empty_level(map_path):
    """Open the level at map_path with no actors in it, creating it if needed. The level belongs to its script."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    # Reuse the level if it exists (deleting a map asset from a commandlet fails), emptied of every actor.
    if eal.does_asset_exist(map_path):
        if not les.load_level(map_path):
            raise RuntimeError(f"cannot load {map_path}")
        actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

        def strangers():
            """(actor, class name) of everything in the level that does not belong to it, read afresh."""
            return [(a, type(a).__name__) for a in actors.get_all_level_actors() if not belongs_to_the_level(a)]

        doomed = strangers()
        for actor, _name in doomed:
            actors.destroy_actor(actor)
        # Checked, not assumed: the list is read again after the destroys (on the street it comes back without the
        # 2,849 actors just destroyed, in the same call of the commandlet).
        left = level_rules.count_by_class(name for _actor, name in strangers())
        if left:
            raise RuntimeError(f"{map_path} is not empty after emptying it: {level_rules.counts_text(left)} could "
                               "not be removed")
        removed = level_rules.count_by_class(name for _actor, name in doomed)
        unreal.log(f"CONTENTION level {map_path} emptied: removed {level_rules.counts_text(removed)}")
    elif not les.new_level(map_path):
        raise RuntimeError(f"cannot create {map_path}")


def save_level(map_path):
    """Save the open level, which must hold exactly one post-process volume: one look per level
    (level_rules.volume_problem, #507, #517). The count is logged, so a build's log shows it."""
    volumes = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
               if isinstance(a, unreal.PostProcessVolume)]
    problem = level_rules.volume_problem(map_path, len(volumes))
    if problem:
        raise RuntimeError(problem)
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError(f"cannot save {map_path}")
    unreal.log(f"CONTENTION level {map_path} saved with {len(volumes)} post-process volume")


def spawn_lighting(L):
    """Overcast daylight in the open level, from a look table (the keys of OVERCAST): a dim sun with a
    wide source angle (soft, short shadows), sky atmosphere, sky light, volumetric clouds, height fog with volumetric
    fog, and an unbound post-process volume (exposure, grade, vignette, no grain, Lumen).

    The volume's settings do reach a -game run when it is the level's only one. Measured on the look-dev level
    (#517): the exposure bias, the EV limits, the film toe and slope, and the shadow and highlight gains each change
    the frame. Earlier notes that one of them "has no effect in the game" were made on levels holding many stacked
    volumes (#507)."""
    sun = spawn(unreal.DirectionalLight, (0, 0, 50000), (0, L["sun_pitch"], L["sun_yaw"]))
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    setp(sc, intensity=L["sun_lux"], light_source_angle=L["sun_source_angle"], atmosphere_sun_light=True,
         light_color=colour(L["sun_colour"]),
         mobility=unreal.ComponentMobility.MOVABLE, cast_cloud_shadows=True)
    # Lighter shadows than a clear day: under cloud the sky fills them in.
    setp(sc, shadow_amount=L["sun_shadow_amount"])
    atmosphere = spawn(unreal.SkyAtmosphere)
    if "aerial_perspective_scale" in L:
        # The engine spells this property without the first "r".
        setp(atmosphere.get_component_by_class(unreal.SkyAtmosphereComponent),
             aerial_pespective_view_distance_scale=L["aerial_perspective_scale"])
    sky = spawn(unreal.SkyLight, (0, 0, 2000))
    skc = sky.get_component_by_class(unreal.SkyLightComponent)
    setp(skc, real_time_capture=True, mobility=unreal.ComponentMobility.MOVABLE, intensity=L["sky_light_intensity"])
    if "sky_light_colour" in L:
        setp(skc, light_color=colour(L["sky_light_colour"]))

    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(fc, fog_density=L["fog_density"], fog_height_falloff=L["fog_falloff"], start_distance=L["fog_start_cm"],
         fog_inscattering_luminance=unreal.LinearColor(*L["fog_inscatter"], 1.0),
         enable_volumetric_fog=True, volumetric_fog_extinction_scale=L["volumetric_fog_extinction"])
    if "fog_cutoff_m" in L:
        setp(fc, fog_cutoff_distance=L["fog_cutoff_m"] * 100.0)
    if "fog2_density" in L:
        second = fc.get_editor_property("second_fog_data")
        setp(second, fog_density=L["fog2_density"], fog_height_falloff=L["fog2_falloff"],
             fog_height_offset=L["fog2_height_m"] * 100.0)
        fc.set_editor_property("second_fog_data", second)

    if L.get("clouds", True):
        clouds = spawn(unreal.VolumetricCloud)
        cc = clouds.get_component_by_class(unreal.VolumetricCloudComponent)
        setp(cc, layer_bottom_altitude=L["cloud_layer_bottom_km"], layer_height=L["cloud_layer_height_km"])

    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0))
    setp(ppv, unbound=True)
    s = ppv.get_editor_property("settings")
    # Exposure: either metered (histogram, with the table's bias and EV limits) or one fixed value; never both.
    exposure = level_rules.exposure(L)
    if exposure["method"] == "manual":
        overrides = {"auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
                     "auto_exposure_apply_physical_camera_exposure": False,
                     "auto_exposure_bias": exposure["bias"]}
    else:
        overrides = {"auto_exposure_method": unreal.AutoExposureMethod.AEM_HISTOGRAM,
                     "auto_exposure_bias": exposure["bias"],
                     "auto_exposure_min_brightness": exposure["min_ev"],
                     "auto_exposure_max_brightness": exposure["max_ev"]}
    overrides.update({
        "color_saturation": unreal.Vector4(1, 1, 1, L["saturation"]),
        "color_contrast": unreal.Vector4(1, 1, 1, L["contrast"]),
        "color_gain": unreal.Vector4(*L["gain"], 1.0),
        "vignette_intensity": L["vignette"],
        "bloom_intensity": L["bloom"],
        "film_grain_intensity": 0.0,
        "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
        "reflection_method": unreal.ReflectionMethod.LUMEN,
    })
    if "film_toe" in L:
        overrides["film_toe"] = L["film_toe"]
    for k, v in overrides.items():
        s.set_editor_property(k, v)
        s.set_editor_property("override_" + k, True)
    ppv.set_editor_property("settings", s)
