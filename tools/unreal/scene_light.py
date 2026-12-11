"""Light presets on any level (#725): the low-sun and overcast rigs of #705 (`Contention.LightRig`) from a scene's setup script.

A scene's setup script (run with UnrealEditor-Cmd.exe -run=pythonscript, like setup_*_map.py) calls:

    import scene_light
    scene_light.ensure_lights()               # adds the sun, sky, fog, clouds and unbound volume the rig drives, if the level lacks them
    scene_light.apply_preset("lowsun")        # sets the rig on those actors, so the saved level carries it
    scene_light.apply_preset("overcast", sun=800, sky=4)   # key=number overrides, as on the console

and saves the level itself (level_rig.save_level). The preset values live in one place, Source/Contention/Private/ContentionLightRig.cpp; this
file only calls it, so a script and a capture run (`-LightPreset`, or `Contention.LightRig <preset>` in a schedule) give the same light.
The command needs a build with the Contention module (the editor target loads it).

The grey-card metering capture (cards.txt) is run_705_meter.ps1; on a level other than the battle map pass -A and -B card positions (sim
metres) that are open ground there."""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402

PRESETS = ("overcast", "lowsun")


def _count(cls):
    return len(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors_of_class(cls))


def has_rig_actors():
    """True when the open level has everything Contention.LightRig drives: a sun, sky light, height fog and an unbound volume."""
    volumes = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors_of_class(unreal.PostProcessVolume)
               if a.get_editor_property("unbound")]
    return bool(_count(unreal.DirectionalLight) and _count(unreal.SkyLight) and _count(unreal.ExponentialHeightFog) and volumes)


def ensure_lights(look=None):
    """Adds the overcast lighting rig (level_rig.spawn_lighting) to the open level unless it already has the actors the presets drive."""
    if has_rig_actors():
        return False
    level_rig.spawn_lighting(look or level_rig.OVERCAST)
    return True


def apply_preset(name, **overrides):
    """Applies a preset to the open level's lights and volume (editor world), with key=number overrides as `Contention.LightRig` takes them."""
    if name not in PRESETS:
        raise ValueError(f"unknown light preset '{name}' (one of {PRESETS})")
    if not has_rig_actors():
        raise RuntimeError("the level lacks a sun, sky light, height fog or unbound post-process volume: call ensure_lights() first")
    command = " ".join(["Contention.LightRig", name] + [f"{k}={v}" for k, v in overrides.items()])
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, command)
    unreal.log(f"CONTENTION scene light: {command}")
