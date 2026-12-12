"""Writes the TownEdge light rig (town_edge_tables.SUN and LIGHT) into the saved level (#748), without rebuilding it.

Run: UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/apply_town_edge_light.py" -unattended
setup_town_edge.py applies the same rig when it builds the level; this is for a level that is already built (and carries the placed sheet houses), after the table changed."""
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import level_rig  # noqa: E402
import scene_light  # noqa: E402
from town_edge_tables import LIGHT, SUN  # noqa: E402

MAP_PATH = "/Game/Maps/TownEdge"

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not les.load_level(MAP_PATH):
    raise RuntimeError(f"cannot load {MAP_PATH}")
scene_light.ensure_lights(level_rig.OVERCAST)
scene_light.apply_preset("lowsun", sun=SUN["lux"], pitch=SUN["pitch"], yaw=SUN["yaw"], **LIGHT)
if not les.save_current_level():
    raise RuntimeError("cannot save the level")
print("CONTENTION TownEdge light written to the level: sun", SUN, "light", LIGHT)
