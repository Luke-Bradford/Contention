"""The look-dev street's smoke (#605): one tall black plume behind the torn block and two smaller smoulders, as level
actors of AContentionSmokePlume (Source/Contention/Private/ContentionSmokePlume.cpp). Cosmetic only (CLAUDE.md rule 3).
Where they stand and how each looks is street_plume_plan.py. The actors draw with /Game/Vfx/M_VfxPuff, which setup_vfx.py
builds; without it they log a warning and draw nothing.

Placed by setup_street_map.py after the cars (the last step of a full rebuild, CONTENTION_STREET_DEBRIS=1): the smoulders
stand on the burnt car and the torn corner, which the debris step has just placed. World position is the same rule as
ContentionCoords (north is -Y).
"""
import unreal

import level_rig
import street_plume_plan as plan

TAG = "StreetPlume"
CLASS_PATH = "/Script/Contention.ContentionSmokePlume"


def remove_old(keep=()):
    """Destroy the level's plume actors except those in keep. Returns the count."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags and a not in keep]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def spawn_all(ground_z, plumes=plan.PLUMES):
    """Place the plumes: ground_z(x, y) is the height in metres of the ground there. The plan is checked and the class
    found before anything in the level changes, and the new actors exist before the old are removed. Returns the count."""
    bad = plan.problems(plumes)
    if bad:
        raise SystemExit("the plumes do not fit:\n  " + "\n  ".join(bad))
    cls = unreal.load_class(None, CLASS_PATH)
    if cls is None:
        raise SystemExit(f"{CLASS_PATH} not found: build the editor first")
    made = []
    for label, x, y, props in plumes:
        actor = level_rig.spawn(cls, (x * 100.0, -y * 100.0, ground_z(x, y) * 100.0))
        actor.set_actor_label(label)
        actor.tags = [unreal.Name(TAG)]
        for key, value in props.items():
            actor.set_editor_property(key, value)
        made.append(actor)
    remove_old(keep=made)
    return len(made)
