"""Dump what the look-dev street's actors draw, for the rebuild check (street_rebuild_diff.py; #600, #599).

Run headless, in a level that is saved (it opens /Game/Maps/Street and changes nothing):
  set CONTENTION_STREET_DUMP=D:/Contention/work/599/dump_before.json
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/street_rebuild_dump.py"
Do it before and after a rebuild, then: python tools/unreal/street_rebuild_diff.py before.json after.json
Per actor: class, tags, location (sim metres), and per mesh component: the mesh asset path, the mesh's bounds in cm, its triangle
count (LOD 0, the source mesh's: get_num_triangles is a Nanite fallback), the material paths and the instance count. The mesh's size and count are there because a mesh of the same id and
path can be an older import (#599).
"""
import json
import os

import unreal

OUT = os.environ.get("CONTENTION_STREET_DUMP")
MAP_PATH = "/Game/Maps/Street"
if not OUT:
    raise SystemExit("set CONTENTION_STREET_DUMP to the JSON file to write")
if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH):
    raise SystemExit(f"cannot load {MAP_PATH}")

_mesh_facts = {}


def mesh_facts(mesh):
    path = mesh.get_path_name()
    if path not in _mesh_facts:
        box = mesh.get_bounding_box()
        size = [round(box.max.x - box.min.x), round(box.max.y - box.min.y), round(box.max.z - box.min.z)]
        _mesh_facts[path] = (size, mesh.get_static_mesh_description(0).get_triangle_count())
    return path, _mesh_facts[path]


records = []
for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    comps = []
    for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
        mesh = comp.get_editor_property("static_mesh")
        if mesh is None:
            continue
        path, (size, tris) = mesh_facts(mesh)
        materials = sorted(m.get_path_name() if m is not None else "None" for m in comp.get_materials())
        instances = comp.get_instance_count() if isinstance(comp, unreal.InstancedStaticMeshComponent) else 0
        comps.append({"mesh": path, "size_cm": size, "triangles": tris, "materials": materials, "instances": instances})
    loc = actor.get_actor_location()
    records.append({"label": actor.get_actor_label(), "class": actor.get_class().get_name(),
                    "tags": sorted(str(t) for t in actor.tags),
                    "location_m": [round(loc.x * 0.01, 3), round(-loc.y * 0.01, 3), round(loc.z * 0.01, 3)],
                    "components": comps})
records.sort(key=lambda r: json.dumps(r, sort_keys=True))
with open(OUT, "w", encoding="utf-8", newline="") as f:
    json.dump(records, f, indent=1)
unreal.log_warning(f"CONTENTION street dump: {len(records)} actors to {OUT}")
