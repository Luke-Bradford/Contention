"""Import Codex's crew-weapon kit (#1031) for the battle view (ContentionCrewKit.h): the machine guns and launchers carried
and deployed, and the AT soldiers without the launcher on their back.

Run headless from the repo root, after setup_units.py (it needs MI_SoldierKit_<f> and SK_Soldier_<f>_3), under the editor lock:
  set CONTENTION_CREW_KIT=D:/Repos/Contention/Saved/Court/Crew1031   (Codex's delivery; this is the default)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -script="<worktree>/tools/unreal/setup_crew_kit.py"

Writes (Content/ lives in Perforce, never git); a re-run replaces them in place:
  /Game/Units/Crew/SM_Crew_<f>_<family>_<state>   one per Props/manifest.json model: LOD0 with LOD 1 and 2 from its files,
      Nanite off (authored LODs), no collision, every slot on MI_SoldierKit_<f> (the brief: reuse the faction's kit instance),
      sockets Muzzle / Grip / Stock from attach_m. The import's bounds must match the manifest's (converted to Unreal axes,
      not sorted, so a turned or mirrored import stops the run).
  /Game/Units/Soldiers/SK_SoldierEmpty_<f>_3      Backs/empty.json: on SK_Soldier_<f>_3's own skeleton (so the battle view
      can swap it onto the same component without restarting the animation), LOD 1 and 2 from their files, the original's
      materials by slot name.
Each source file's sha256 is checked against its manifest first. Nothing else is touched: the importer's staging folders and the
materials it makes there are deleted (only /Game/Units/Crew/_in_*).
"""
import json
import os
import shutil
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crew_kit  # noqa: E402  (this folder: pure rules and tests)

SOURCE = os.environ.get("CONTENTION_CREW_KIT", "D:/Repos/Contention/Saved/Court/Crew1031")
ROOT = "/Game/Units/Crew"
SOLDIER_DIR = "/Game/Units/Soldiers"
KIT = "/Game/Units/Materials/MI_SoldierKit_{}"

assets = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
STATIC_MESH_TOOLS = unreal.new_object(unreal.StaticMeshEditorSubsystem)
SKELETAL_MESH_TOOLS = unreal.new_object(unreal.SkeletalMeshEditorSubsystem)


def log(text):
    unreal.log(f"CONTENTION crew kit: {text}")


def checked(path, sha):
    with open(path, "rb") as f:
        got = crew_kit.sha256(f.read())
    if got != sha:
        raise SystemExit(f"{path}: sha256 {got} is not the manifest's {sha}")
    return path


def run_task(path, folder, name, options=None):
    task = unreal.AssetImportTask()
    for k, v in dict(filename=os.path.abspath(path), destination_path=folder, destination_name=name, automated=True,
                     replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    if options is not None:
        task.set_editor_property("options", options)
    assets.import_asset_tasks([task])
    return [str(p).split(".")[0] for p in task.get_editor_property("imported_object_paths")]


def import_prop(model):
    faction, family, state = model["faction"], model["family"], model["state"]
    name = crew_kit.asset_name(faction, family, state)
    kit = unreal.load_asset(KIT.format(faction))
    if kit is None:
        raise SystemExit(f"{name}: missing {KIT.format(faction)} (run setup_units.py first)")
    folder = os.path.join(SOURCE, "Props")
    lods = model["lods"]
    # The glTF importer puts the mesh in a folder of its own (<file>/StaticMeshes/) beside a material for the Kit slot: import
    # into a staging folder, then move the mesh to its name and drop the folder (setup_buildings_r20.py does the same).
    staging = f"{ROOT}/_in_{name}"
    made = run_task(checked(os.path.join(folder, lods[0]["file"]), lods[0]["sha256"]), staging, name)
    meshes = [m for m in (unreal.load_asset(p) for p in made) if isinstance(m, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise SystemExit(f"{name}: the import made {len(meshes)} static meshes, expected 1 ({made})")
    mesh = meshes[0]
    for lod in lods[1:]:
        path = checked(os.path.join(folder, lod["file"]), lod["sha256"])
        if STATIC_MESH_TOOLS.import_lod(mesh, lod["level"], path) != lod["level"]:
            raise SystemExit(f"{name}: LOD {lod['level']} was not imported")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)  # the authored LODs stand (setup_units.py import_weapon does the same)
    mesh.set_editor_property("nanite_settings", nanite)
    STATIC_MESH_TOOLS.remove_collisions(mesh)
    for i, slot in enumerate(mesh.static_materials):
        if str(slot.material_slot_name) != "Kit":
            raise SystemExit(f"{name}: slot {slot.material_slot_name!r}, expected the one Kit slot")
        mesh.set_material(i, kit)
    for socket_name in crew_kit.SOCKET_NAMES:
        old = mesh.find_socket(socket_name)
        if old:
            mesh.remove_socket(old)
    for socket_name, (x, y, z) in crew_kit.sockets_cm(lods[0]):
        socket = unreal.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", socket_name)
        socket.set_editor_property("relative_location", unreal.Vector(x, y, z))
        mesh.add_socket(socket)
    box = mesh.get_bounding_box()
    got = ((box.min.x, box.min.y, box.min.z), (box.max.x, box.max.y, box.max.z))
    problems = crew_kit.bounds_problems(name, crew_kit.bounds_cm(lods[0]["bounds_m"]), got)
    if problems:
        raise SystemExit("; ".join(problems))
    mesh.modify(True)
    eal.save_loaded_asset(mesh, False)
    target = f"{ROOT}/{name}"
    if eal.does_asset_exist(target) and not eal.delete_asset(target):
        raise SystemExit(f"{name}: cannot replace {target}")
    here = str(mesh.get_path_name()).split(".")[0]
    if not eal.rename_asset(here, target):
        raise SystemExit(f"{name}: could not move {here} to {target}")
    mesh = unreal.load_asset(target)
    for socket_name, want in crew_kit.sockets_cm(lods[0]):   # read back after the save and move (review-lessons 59)
        socket = mesh.find_socket(socket_name)
        loc = socket.get_editor_property("relative_location") if socket else None
        if loc is None or max(abs(loc.x - want[0]), abs(loc.y - want[1]), abs(loc.z - want[2])) > 0.01:
            raise SystemExit(f"{name}: socket {socket_name} is {loc} after the save, expected {want}")
    log(f"{name}: {mesh.get_num_lods()} LODs, {mesh.get_num_triangles(0)}/{mesh.get_num_triangles(2)} triangles LOD0/2, "
        f"bounds ({got[0][0]:.1f}, {got[0][1]:.1f}, {got[0][2]:.1f}) to ({got[1][0]:.1f}, {got[1][1]:.1f}, {got[1][2]:.1f}) cm, "
        f"sockets {[s for s, _ in crew_kit.sockets_cm(lods[0])]}")
    return name


def clear_staging():
    """Delete the staging folders (ROOT/_in_*) and what the importer left in them (its Kit material). The editor cannot always
    clear a glTF import's nested folders (eal.delete_directory fails on them), so the files go from disk too, only under
    Content/Units/Crew/_in_*."""
    content = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    crew = os.path.join(content, "Units", "Crew")
    for path in sorted(str(p).split(".")[0] for p in eal.list_assets(ROOT, recursive=True, include_folder=False)):
        if not path.startswith(ROOT + "/"):
            raise SystemExit(f"{path} is not under {ROOT}")
        if path.startswith(ROOT + "/_in_"):
            log(f"deleting import leftover {path}: {eal.delete_asset(path)}")
    if os.path.isdir(crew):
        for entry in sorted(os.listdir(crew)):
            full = os.path.normpath(os.path.join(crew, entry))
            if entry.startswith("_in_") and os.path.dirname(full) == crew and os.path.isdir(full):
                eal.delete_directory(f"{ROOT}/{entry}")
                if os.path.isdir(full):
                    shutil.rmtree(full)
                log(f"removed staging folder {full}")


def import_empty_back(faction, files, records):
    name = crew_kit.empty_back_name(faction)
    original_path = f"{SOLDIER_DIR}/SK_Soldier_{faction}_{crew_kit.EMPTY_BACK_VARIANT}"
    original = unreal.load_asset(original_path)
    if original is None:
        raise SystemExit(f"{name}: missing {original_path} (run setup_units.py first)")
    skeleton = original.get_editor_property("skeleton")
    sha = {r["file"]: r["sha256"] for r in records}
    folder = os.path.join(SOURCE, "Backs")
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=True, import_materials=False, import_textures=False,
                     import_animations=False, create_physics_asset=False, skeleton=skeleton,
                     mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH).items():
        ui.set_editor_property(k, v)
    run_task(checked(os.path.join(folder, files[0]), sha[files[0]]), SOLDIER_DIR, name, ui)
    mesh = unreal.load_asset(f"{SOLDIER_DIR}/{name}")
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise SystemExit(f"{name}: the import made no skeletal mesh")
    if mesh.get_editor_property("skeleton") != skeleton:
        raise SystemExit(f"{name}: imported on {mesh.get_editor_property('skeleton').get_path_name()}, "
                         f"not {skeleton.get_path_name()}: the battle view could not swap it onto the same animation")
    for level, file in enumerate(files[1:], start=1):
        if SKELETAL_MESH_TOOLS.import_lod(mesh, level, checked(os.path.join(folder, file), sha[file])) != level:
            raise SystemExit(f"{name}: LOD {level} was not imported")
    extra = list(range(len(files), SKELETAL_MESH_TOOLS.get_lod_count(mesh)))
    if extra:
        SKELETAL_MESH_TOOLS.remove_lods(mesh, extra)
    by_slot = {str(m.get_editor_property("material_slot_name")): m.get_editor_property("material_interface")
               for m in original.get_editor_property("materials")}
    slots = []
    for sm in mesh.get_editor_property("materials"):
        slot_name = str(sm.get_editor_property("material_slot_name"))
        if slot_name not in by_slot:
            raise SystemExit(f"{name}: slot {slot_name!r} is not one of {original_path}'s {sorted(by_slot)}")
        slots.append(unreal.SkeletalMaterial(material_interface=by_slot[slot_name],
                                             material_slot_name=sm.get_editor_property("material_slot_name")))
    if [str(s.get_editor_property("material_slot_name")) for s in slots] != list(by_slot):
        raise SystemExit(f"{name}: slots {[str(s.get_editor_property('material_slot_name')) for s in slots]} are not "
                         f"{original_path}'s {list(by_slot)} in order")
    mesh.set_editor_property("materials", slots)
    eal.save_loaded_asset(mesh, False)
    log(f"{name}: {SKELETAL_MESH_TOOLS.get_lod_count(mesh)} LODs on {skeleton.get_path_name()}, slots {list(by_slot)}")


def main():
    with open(os.path.join(SOURCE, "Props", "manifest.json"), encoding="utf-8") as f:
        props = json.load(f)
    with open(os.path.join(SOURCE, "Backs", "empty.json"), encoding="utf-8") as f:
        backs = json.load(f)
    problems = crew_kit.check_props(props) + crew_kit.check_backs(backs)
    if problems:
        raise SystemExit("crew kit manifests: " + "; ".join(problems))
    # Every source file is checked before the first import replaces anything (review-lessons 104).
    for model in props["models"]:
        for lod in model["lods"]:
            checked(os.path.join(SOURCE, "Props", lod["file"]), lod["sha256"])
    for rec in backs:
        checked(os.path.join(SOURCE, "Backs", rec["file"]), rec["sha256"])
    try:
        made = {import_prop(model) for model in props["models"]}
    finally:
        try:
            clear_staging()   # also after a refused import: nothing of it stays
        except Exception as e:  # noqa: BLE001  (a cleanup must not hide the import's own error)
            log(f"WARNING: could not clear the staging folders under {ROOT}: {e}")
    for faction, files in crew_kit.backs_by_faction(backs).items():
        import_empty_back(faction, files, backs)
    log(f"done: {len(made)} props, {len(crew_kit.backs_by_faction(backs))} empty-back soldiers")


if __name__ == "__main__":
    main()
