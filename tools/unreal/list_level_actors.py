"""Lists the actors of a level with a mesh (label, location in sim metres, size in metres) so a scene's object register can name them (#725).

  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/list_level_actors.py"   with CONTENTION_LIST_ARGS="/Game/Maps/Street D:/Contention/work/725/street_actors.txt"

Arguments in the environment variable CONTENTION_LIST_ARGS (the commandlet passes none): the level (default /Game/Maps/Street) and the text file to write (default: the log only). One line per actor:
label, class, x y (sim metres: x east, y north = -world Y), size x y z in metres. A register object's "actors" list names labels from here."""
import os

import unreal

args = os.environ.get("CONTENTION_LIST_ARGS", "").split()
level = args[0] if len(args) > 0 else "/Game/Maps/Street"
out = args[1] if len(args) > 1 else None
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(level)
lines = []
for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if not actor.get_components_by_class(unreal.MeshComponent):
        continue
    origin, extent = actor.get_actor_bounds(False)
    lines.append(f"{actor.get_actor_label()}\t{type(actor).__name__}\t{origin.x / 100:.1f} {-origin.y / 100:.1f}\t"
                 f"{2 * extent.x / 100:.1f} {2 * extent.y / 100:.1f} {2 * extent.z / 100:.1f}")
text = "\n".join(sorted(lines)) + "\n"
if out:
    open(out, "w", encoding="utf-8").write(text)
unreal.log(f"CONTENTION {len(lines)} mesh actors in {level}")
