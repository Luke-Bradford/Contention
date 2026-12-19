"""Install Codex's closed driving hulls and the door marks' materials (#1174, Refs #907; tools/art/court/CLOSED_HULLS.md,
PLATE_SCARS.md, DENTS.md) in the game's own folders.

Headless from the repo root, each run under the editor lock, in this order (folders and names in ltv_marks_rules.py):
  set CONTENTION_COURT=<folder>   (Codex's private packs; default: Saved/Court in the main checkout, found through git's common
                                  dir so a lane worktree reads the same packs)
  set CONTENTION_MARKS_PART=closed    UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_ltv_marks.py"
  set CONTENTION_MARKS_PART=build     (same, -nullrhi)
  set CONTENTION_MARKS_PART=verify    (same, -AllowCommandletRendering instead of -nullrhi: a second process, DENTS.md "after the
                                      editor gap")

closed: checks hulls.json against its pin (CLOSED_HULLS.md 1) and closed_release.json, and every FBX against both; imports the
  four <unit>_closed_<intact|damaged> hulls through Interchange (each LOD file its own import, copied into the hull's LOD slot:
  Codex found the legacy importer dropped triangles), checks every LOD's triangle count, puts the faction's run-13 material on
  every slot, copies the run-13 hull's Turret socket (checked against doors.json's turret_cm), no Nanite, collision or lightmap
  UVs, full-precision UVs (the wheel channels), screen sizes 1 / .3 / .12; then `lods`.
lods: the 24 driving door meshes' LOD screen sizes scaled by their radius against their unit's damaged carrier (Codex's
  door_lods.screen_sizes, CLOSED_HULLS.md 3), and the carriers and closed hulls checked on 1 / .3 / .12. setup_ltv_doors.py calls
  apply_lods() after a door reimport (CLOSED_HULLS.md 4: "Reapply after a Run13 or door reimport").
lods_stock: the 24 door meshes back on 1 / .3 / .12 (the "before" side of the switch A/B; `lods` puts the scaled sizes back).
build: checks plates.json, the Crease907 pack and dent_release.json's pins, then into empty folders: Plate13 (Codex's
  plate_import.build for adc, edp and char: the marked whole or broken door's material, every corner and mark from custom
  primitive data) and Dent (Codex's crease_import.run with scored_root: 32 instances of M_Scored_<adc|edp|char> with the fold
  sheets, the corners in each instance and the marks from custom primitive data 16..31).
verify: Codex's crease_import.run(verify=True) on the Dent folder, Plate13's parameters, his crease_probe on the stock bent meshes
  with the Dent folder (each strike inside its projected plate at both heights, empty and cleared data equal to the fold), and
  the parents' shader instruction counts.

Nothing here changes a mesh's material: the battle view binds Plate13 or the Dent instance on a door panel only while that door
has marks (ContentionBattleView.cpp BindDoorPaint), and draws the closed hulls itself (SingleHull).
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT_TOOLS = os.path.join(REPO, "tools", "art", "court")
sys.path.insert(0, HERE)
import level_rig  # noqa: E402  (this folder)
import ltv_doors_table  # noqa: E402  (this folder: the pinned doors.json)
import ltv_marks_rules as rules  # noqa: E402  (this folder: the pure rules)
import setup_ltv_crease as crease_setup  # noqa: E402  (this folder: Codex's crease modules pointed at our Crease folder)

FBX_FLAG = "Interchange.FeatureFlags.Import.FBX"
TURRET_AGREE_CM = 1.0       # the run-13 hull's Turret socket against doors.json's turret_cm (as setup_ltv_doors.py)

eal = unreal.EditorAssetLibrary  # a class: no editor state is made by importing this module (setup_ltv_doors.py imports it)
_mesh_tools = None


def mesh_tools():
    """The static mesh editor subsystem, made on first use (get_editor_subsystem gives None in a commandlet)."""
    global _mesh_tools
    if _mesh_tools is None:
        _mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)
    return _mesh_tools


def log(text):
    unreal.log(f"CONTENTION marks: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def court():
    return Path(os.environ.get("CONTENTION_COURT") or crease_setup.main_checkout() / "Saved" / "Court")


def load(path, kind):
    asset = eal.load_asset(path)
    return asset if isinstance(asset, kind) else None


def empty_folder(folder):
    """Deletes every asset in folder (ours alone: nothing on disk references these; the battle view binds them at run time) and
    the folder."""
    if not eal.does_directory_exist(folder):
        return
    for path in eal.list_assets(folder, recursive=True, include_folder=False):
        if not path.startswith(folder + "/") or not eal.delete_asset(path.split(".")[0]):
            raise RuntimeError(f"cannot delete {path}")
    if not eal.delete_directory(folder) or eal.does_directory_exist(folder):
        raise RuntimeError(f"{folder} could not be removed")


# --- closed hulls -----------------------------------------------------------------------------------------------------------

def closed_sources():
    """{fbx name: record} and doors.json's mounts, after checking hulls.json's pin, closed_release.json, the split kit's doors.json
    pin and every FBX's hash. Nothing is written before this passes."""
    folder = court() / "Closed907"
    hulls_path = folder / "hulls.json"
    doors_path = court() / "Body916" / "Panels" / "doors.json"
    for path in (hulls_path, doors_path):
        if not path.is_file():
            raise SystemExit(f"{path} not found: set CONTENTION_COURT to the folder holding Codex's Court packs")
    if sha256(hulls_path) != rules.HULLS_SHA256:
        raise SystemExit(f"{hulls_path}: sha256 {sha256(hulls_path)} is not CLOSED_HULLS.md's {rules.HULLS_SHA256}")
    if sha256(doors_path) != ltv_doors_table.DOORS_SHA256:
        raise SystemExit(f"{doors_path} is not the pinned split kit")
    with open(os.path.join(COURT_TOOLS, "closed_release.json"), encoding="utf-8") as f:
        release = json.load(f)
    files = rules.closed_files(release, json.loads(hulls_path.read_bytes()), ltv_doors_table.DOORS_SHA256)
    for name, rec in sorted(files.items()):
        if sha256(folder / name) != rec["sha256"]:
            raise SystemExit(f"{folder / name}: not the file closed_release.json pins")
    log(f"{hulls_path} and its {len(files)} FBXs match their pins")
    return folder, files, json.loads(doors_path.read_bytes())["mounts"]


def import_one(path, folder, name):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=str(path), destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, unreal.StaticMesh)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} static meshes, expected 1")
    return found[0]


def triangles(mesh, lod):
    return mesh.get_static_mesh_description(lod).get_triangle_count()


def import_closed():
    folder, files, mounts = closed_sources()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    was = unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG)
    materials = {}
    for unit in rules.UNITS:
        path = f"{rules.VEHICLES}/Run13/M_Vehicle_{unit.split('_')[0]}"
        materials[unit] = load(path, unreal.MaterialInterface)
        if not materials[unit]:
            raise SystemExit(f"{path} is missing: run setup_vehicles_r13.py first")
    staging = f"{rules.CLOSED}/_incoming"
    if eal.does_directory_exist(staging) and not eal.delete_directory(staging):
        raise SystemExit(f"cannot clear {staging}")
    made = []
    try:
        if not was:   # CLOSED_HULLS.md 2: "Import ... with UE 5.8 Interchange"
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 1")
            if not unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG):
                raise SystemExit(f"could not turn {FBX_FLAG} on for the hull import")
        for unit in rules.UNITS:
            for pose in rules.POSES:
                name = rules.closed_name(unit, pose)
                mesh = import_one(folder / rules.closed_fbx(unit, pose, 0), staging, name)
                for lod in (1, 2):
                    # Each LOD file through Interchange as its own mesh, then copied into the hull's LOD slot.
                    part = import_one(folder / rules.closed_fbx(unit, pose, lod), staging, f"{name}_part{lod}")
                    if not mesh_tools().set_lod_from_static_mesh(mesh, lod, part, 0, True):
                        raise SystemExit(f"{name}: LOD {lod} was not set from {part.get_name()}")
                nanite = mesh.get_editor_property("nanite_settings")
                nanite.set_editor_property("enabled", False)
                mesh.set_editor_property("nanite_settings", nanite)
                mesh_tools().remove_collisions(mesh)
                for lod in range(mesh_tools().get_lod_count(mesh)):
                    b = mesh_tools().get_lod_build_settings(mesh, lod)
                    b.set_editor_property("generate_lightmap_u_vs", False)
                    b.set_editor_property("use_full_precision_u_vs", True)   # the run-13 wheel channels ride in UV1/UV2 (#634)
                    mesh_tools().set_lod_build_settings(mesh, lod, b)
                mesh_tools().set_lod_screen_sizes(mesh, list(rules.LOD_SCREEN_SIZES))
                slots = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
                if not slots or any(s.rstrip("0123456789_.") != "ltv_vehicle" for s in slots):
                    raise SystemExit(f"{name}: material slots {slots}, expected ltv_vehicle only")
                for i in range(len(slots)):
                    mesh.set_material(i, materials[unit])
                hull = load(rules.run13_hull(unit, pose), unreal.StaticMesh)
                sock = hull.find_socket("Turret") if hull else None
                if not sock:
                    raise SystemExit(f"{rules.run13_hull(unit, pose)} has no Turret socket: run setup_vehicles_r13.py first")
                at = sock.get_editor_property("relative_location")
                want = mounts[f"{unit}_{pose}"]["turret_cm"]
                if max(abs(a - b) for a, b in zip((at.x, at.y, at.z), want)) > TURRET_AGREE_CM:
                    raise SystemExit(f"{name}: the run-13 Turret socket {at} is not doors.json's turret_cm {want}")
                new = unreal.StaticMeshSocket(mesh)
                new.set_editor_property("socket_name", "Turret")
                new.set_editor_property("relative_location", at)
                mesh.add_socket(new)
                if mesh_tools().get_lod_count(mesh) != 3:
                    raise SystemExit(f"{name}: {mesh_tools().get_lod_count(mesh)} LODs, expected 3")
                for lod in range(3):
                    got, rec = triangles(mesh, lod), files[rules.closed_fbx(unit, pose, lod)]
                    if got != rec["triangles"]:
                        raise SystemExit(f"{name} LOD{lod}: {got} triangles, hulls.json says {rec['triangles']}")
                eal.save_loaded_asset(mesh)
                made.append(name)
                log(f"{name}: {[triangles(mesh, lod) for lod in range(3)]} triangles, Turret at {at}")
    except BaseException:  # SystemExit too: nothing half-imported is left behind; the old hulls stay
        eal.delete_directory(staging)
        raise
    finally:
        if not was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 0")
    # The LOD parts and the materials the importer made go before the move (the staging folder holds only this run's imports).
    for path in eal.list_assets(staging, recursive=True):
        base = path.split(".")[0]
        if base.rsplit("/", 1)[-1] not in made:
            eal.delete_asset(base)
    for name in made:
        final = f"{rules.CLOSED}/{name}"
        if eal.does_asset_exist(final) and not eal.delete_asset(final):
            raise SystemExit(f"cannot replace {final}; the new import is in {staging}")
        if not eal.rename_asset(f"{staging}/{name}", final):
            raise SystemExit(f"cannot move {staging}/{name} to {final}")
    if not eal.delete_directory(staging):
        unreal.log_warning(f"CONTENTION marks: cannot delete {staging} (empty after the move): remove it by hand")
    eal.save_directory(rules.CLOSED, only_if_is_dirty=False, recursive=True)
    log(f"{len(made)} closed hulls in {rules.CLOSED}")


def set_sizes(mesh, sizes):
    """LOD screen sizes of mesh to sizes, saved."""
    mesh.modify(True)
    mesh_tools().set_lod_screen_sizes(mesh, list(sizes))
    if not eal.save_loaded_asset(mesh, False):
        raise RuntimeError(f"cannot save {mesh.get_path_name()}")


def apply_lods(stock=False):
    """CLOSED_HULLS.md 3: each driving door's screen sizes from its radius against the unit's damaged carrier (stock: 1 / .3 / .12
    on every door); the carriers and any closed hull on 1 / .3 / .12. Returns the count of door meshes set."""
    count = 0
    for unit in rules.UNITS:
        carrier = load(rules.damaged_carrier(unit), unreal.StaticMesh)
        if not carrier:
            raise SystemExit(f"{rules.damaged_carrier(unit)} is missing: run setup_ltv_doors.py first")
        radius = carrier.get_bounds().sphere_radius
        hulls = [rules.damaged_carrier(unit), rules.damaged_carrier(unit).replace("_damaged_", "_intact_")]
        hulls += [f"{rules.CLOSED}/{rules.closed_name(unit, p)}" for p in rules.POSES]
        for path in hulls:
            mesh = load(path, unreal.StaticMesh)
            if mesh:
                set_sizes(mesh, rules.LOD_SCREEN_SIZES)
        for path in rules.driving_panels(unit):
            panel = load(path, unreal.StaticMesh)
            if not panel:
                raise SystemExit(f"{path} is missing: run setup_ltv_doors.py first")
            sizes = list(rules.LOD_SCREEN_SIZES) if stock else rules.door_lod_sizes(panel.get_bounds().sphere_radius, radius)
            set_sizes(panel, sizes)
            count += 1
            log(f"{path}: screen sizes {[round(s, 5) for s in sizes]}")
    log(f"{count} driving door meshes on {'stock' if stock else 'radius-scaled'} screen sizes")
    return count


# --- marks -----------------------------------------------------------------------------------------------------------------

def mark_sources(crease):
    """(plates, folds) after the crease install's own checks (plates.json against crease.PIN, the pack against
    crease_release.json) and dent_release.json's pins."""
    plates, folds = crease_setup.sources()
    crease_setup.check_sources(crease, plates, folds)
    with open(os.path.join(COURT_TOOLS, "dent_release.json"), encoding="utf-8") as f:
        rules.dent_release(json.load(f), crease.PIN, crease.MASK_PIN)
    return plates, folds


def build():
    with crease_setup.codex() as (crease, kit):
        plates, folds = mark_sources(crease)
        import plate_import
        empty_folder(rules.PLATE)
        for side in rules.SIDES:
            mat = plate_import.build(side, folder=rules.PLATE)
            if not eal.save_loaded_asset(mat, False):
                raise RuntimeError(mat.get_path_name())
        empty_folder(rules.DENT)
        kit.run(plates, folds, scored_root=rules.DENT)   # Codex's build into the empty folder (it refuses one that exists)
        made = eal.list_assets(rules.DENT, recursive=True, include_folder=False)
        if len(made) != rules.DENT_ASSETS:
            raise RuntimeError(f"{rules.DENT} holds {len(made)} assets, expected {rules.DENT_ASSETS}")
    log(f"built 3 Plate13 parents in {rules.PLATE} and {len(made)} assets in {rules.DENT}; run CONTENTION_MARKS_PART=verify "
        "in a new process with rendering")


def shader_stats(paths):
    for path in paths:
        mat = load(path, unreal.MaterialInterface)
        stats = unreal.MaterialEditingLibrary.get_statistics(mat) if mat else None
        if stats is None:
            log(f"{path}: no statistics")
            continue
        log(f"{path}: {stats.get_editor_property('num_pixel_shader_instructions')} pixel / "
            f"{stats.get_editor_property('num_vertex_shader_instructions')} vertex shader instructions, "
            f"{stats.get_editor_property('num_samplers')} samplers")


def verify():
    with crease_setup.codex() as (crease, kit):
        plates, folds = mark_sources(crease)
        kit.run(plates, folds, verify=True, scored_root=rules.DENT)   # Codex's verify of the Dent folder
        import plate_import
        mel = unreal.MaterialEditingLibrary
        for side in rules.SIDES:
            path = f"{rules.PLATE}/M_Plate13_{side}"
            mat = load(path, unreal.Material)
            if not mat or set(map(str, mel.get_vector_parameter_names(mat))) != set(plate_import.NAMES):
                raise SystemExit(f"{path}: missing or not Codex's eight primitive-data vectors")
        for name, _, _ in crease.bindings():
            mi = load(rules.dent_instance(name), unreal.MaterialInstanceConstant)
            if not mi:
                raise SystemExit(f"{rules.dent_instance(name)} is missing")
        rows = crease_setup.resolve(crease, instances=True)
        crease_setup.probe(rows, plates, folds, scored_root=rules.DENT)
    log("Dent and Plate13 verified")
    shader_stats([f"{rules.PLATE}/M_Plate13_{s}" for s in rules.SIDES] + [f"{rules.DENT}/M_Scored_{s}" for s in rules.SIDES]
                 + [f"{crease_setup.rules.OUT}/M_Fold_{s}" for s in rules.SIDES])


def main():
    PART = os.environ.get("CONTENTION_MARKS_PART", "")
    if PART == "closed":
        import_closed()
        apply_lods()
    elif PART == "lods":
        apply_lods()
    elif PART == "lods_stock":
        apply_lods(stock=True)
    elif PART == "build":
        build()
    elif PART == "verify":
        verify()
    else:
        raise SystemExit(f"CONTENTION_MARKS_PART={PART!r}: expected closed, lods, lods_stock, build or verify")
    print(f"CONTENTION marks ready ({PART})")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION marks: FAILED: {e}")
        raise
