"""Writes the TownEdge light rig (town_edge_tables.SUN, LIGHT and SKY) into the saved level (#748, #754), without rebuilding it.

Run: UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/apply_town_edge_light.py" -unattended
Optional arguments after the script path override the table's sky for a test run: `-script="<...>/apply_town_edge_light.py <asset path | captured> [source angle]"`.
setup_town_edge.py applies the same rig when it builds the level; this is for a level that is already built (and carries the placed sheet houses), after the table changed.

The rig line (sun, sky multiplier, fog, haze) is `Contention.LightRig`'s, applied to the editor world and saved with the level. The sky light's own source is not a rig key: this
script sets it from town_edge_tables.SKY: the sky atmosphere captured live (arm A, aerosol haze), or a specified cubemap turned by `angle` degrees (arm B, an HDRI)."""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import level_rig  # noqa: E402
import scene_light  # noqa: E402
from town_edge_tables import LIGHT, SKY, SUN  # noqa: E402

MAP_PATH = "/Game/Maps/TownEdge"


def set_sky_source(sky):
    """`sky` is town_edge_tables.SKY: {"cubemap": None} for the live capture of the atmosphere, or {"cubemap": "/Game/...", "angle": degrees}."""
    lights = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.SkyLight)]
    if len(lights) != 1:
        raise RuntimeError(f"expected one sky light, found {len(lights)}")
    comp = lights[0].get_editor_property("light_component")
    if sky.get("cubemap"):
        cube = unreal.load_asset(sky["cubemap"])
        if cube is None or not isinstance(cube, unreal.TextureCube):
            raise RuntimeError(f"{sky['cubemap']} is not a texture cube (import_town_edge_sky.py makes it)")
        comp.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        comp.set_editor_property("cubemap", cube)
        comp.set_editor_property("source_cubemap_angle", float(sky.get("angle", 0.0)))
        comp.set_editor_property("real_time_capture", False)
    else:
        comp.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
        comp.set_editor_property("cubemap", None)
        comp.set_editor_property("real_time_capture", True)
    comp.recapture_sky()


def main(argv):
    sky = dict(SKY)
    if argv:
        if len(argv) > 2 or not (argv[0] == "captured" or argv[0].startswith("/Game/")):
            raise RuntimeError(f"expected `<asset path | captured> [angle]`, got {argv}")
        sky = {"cubemap": None if argv[0] == "captured" else argv[0], "angle": float(argv[1]) if len(argv) > 1 else 0.0}
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP_PATH):
        raise RuntimeError(f"cannot load {MAP_PATH}")
    scene_light.ensure_lights(level_rig.OVERCAST)
    scene_light.apply_preset("lowsun", sun=SUN["lux"], pitch=SUN["pitch"], yaw=SUN["yaw"], **LIGHT)
    set_sky_source(sky)
    if not les.save_current_level():
        raise RuntimeError("cannot save the level")
    print("CONTENTION TownEdge light written to the level: sun", SUN, "light", LIGHT, "sky", sky)


main(sys.argv[1:])
