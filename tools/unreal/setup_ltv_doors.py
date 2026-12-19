"""Install Codex's split light-vehicle kit (#907, tools/art/court/DOORS.md, WRECK_KIT.md) in the project's own folders.

Run headless from the repo root under the editor lock:
  set CONTENTION_COURT=<folder>   (Codex's private packs; default: Saved/Court in the main checkout, found through git's
                                  common dir so a lane worktree reads the same packs)
  set CONTENTION_LTV_DOORS_PART=all|wreck|driving   (default all)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_ltv_doors.py"

Writes (Content/ lives in Perforce, never git):
  /Game/Units/Vehicles/Combat/Wreck13/SM_<unit>_<part>      the 48 Wreck13 parts (ContentionUnitArt::Wreck13Path), Nanite
  /Game/Units/Vehicles/Combat/Wreck13/M_Wreck13Char          the Wreck13-only burnt finish (Codex's #907 colour diagnosis:
                                                             the vertex paint mapped into the burnt range; M_BurntSteel stays
                                                             on the step-2 kit)
  /Game/Units/Vehicles/Combat/Wreck13/Doors/SM_<unit>_<label>_carrier, _<key>_<shape>
                                                             the LTV wreck bodies with open door holes and their 72 panels;
                                                             each carrier has Door_<key> sockets (mount_m in cm) as well as
                                                             Turret, Fire, Smoke and Hatch_N
  /Game/Units/Vehicles/Doors/SM_<unit>_<intact|damaged>_carrier, SM_<unit>_<key>_<shape>
                                                             the driving LTV: hull with four door holes (+ the turret's
                                                             "Turret" socket, copied from SM_<unit>_Hull / _Hull_Damaged) and
                                                             the 24 door panels; three LODs each, no Nanite, no collision,
                                                             the faction's run-13 material (M_Vehicle_<adc|edp>, #634)
The wreck part is Codex's own builder (tools/art/court/wreck_import.py and the modules it imports, never edited), pointed at
/Game/Units/Vehicles/Combat instead of /Game/Bench/Court/Combat: nothing under /Game/Bench is touched, and the step-2 kit
there (M_BurntSteel) keeps its look. Its run() checks every record and FBX hash (wrecks.json, wreck_doors.json); this script
checks the two index files against their pins and every driving FBX against doors.json first, before anything is written.
The driving meshes are imported into Doors/_incoming and moved only when all 28 are in.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT_TOOLS = os.path.join(REPO, "tools", "art", "court")
sys.path.insert(0, HERE)
import level_rig  # noqa: E402  (this folder)
import ltv_doors_table  # noqa: E402  (this folder: the pinned doors.json and its key / shape / pose names)


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    return Path(common).parent


COURT = Path(os.environ.get("CONTENTION_COURT") or main_checkout() / "Saved" / "Court")
WRECKS = COURT / "Wreck1040" / "Import"
ASH = COURT / "Body916" / "Ash"
PANELS = COURT / "Body916" / "Panels"
# WRECK_KIT.md: "The SHA-256 of wrecks.json is 46d4...50b4"; DOORS.md: "The SHA-256 of Ash/wreck_doors.json is e6cd...b497".
PINS = {WRECKS / "wrecks.json": "46d41b542777818393cb80e9cf1dabe489a48512b155f1b9d58b50f5e9c050b4",
        ASH / "wreck_doors.json": "e6cd53da7e67ed0d687c17de7fc87b732c9c1ff4f6058d688acba6ec928b2497",
        PANELS / "doors.json": ltv_doors_table.DOORS_SHA256}
FOLDER = "/Game/Units/Vehicles/Combat"     # Codex's FOLDER; Wreck13 = FOLDER/Wreck13 (ContentionUnitArt::Wreck13Path)
DRIVE = "/Game/Units/Vehicles/Doors"       # ContentionUnitArt::LtvDoorPath
STAGING = f"{DRIVE}/_incoming"
VEHICLES = "/Game/Units/Vehicles"
LOD_SCREEN_SIZES = (1.0, 0.3, 0.12)        # as the run-13 hulls (setup_vehicles_r13.py)
TURRET_AGREE_CM = 1.0                      # the hull's Turret socket against doors.json's turret_cm
PART = os.environ.get("CONTENTION_LTV_DOORS_PART", "all")

eal = unreal.EditorAssetLibrary
assets = unreal.AssetToolsHelpers.get_asset_tools()
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet


def log(text):
    unreal.log(f"CONTENTION ltv doors: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def driving_groups():
    """[(asset name, FBX stem, unit)] of the driving kit: per unit two carriers and 4 keys x 3 shapes."""
    out = []
    for unit in ltv_doors_table.UNITS:
        out += [(f"SM_{unit}_{pose}_carrier", f"{unit}_{pose}_carrier", unit) for pose in ltv_doors_table.POSES]
        out += [(f"SM_{unit}_{key}_{shape}", f"{unit}_{key}_{shape}", unit)
                for key in ltv_doors_table.KEYS for shape in ltv_doors_table.SHAPES]
    return out


def check_sources():
    """Every pinned index and every driving FBX, before anything is written; returns doors.json."""
    for path, pin in PINS.items():
        if not path.is_file():
            raise SystemExit(f"{path} not found: set CONTENTION_COURT to the folder holding Codex's Court packs")
        got = sha256(path)
        if got != pin:
            raise SystemExit(f"{path}: sha256 {got} is not the pinned {pin}")
    doors = json.loads((PANELS / "doors.json").read_bytes())
    for _, stem, _ in driving_groups():
        for lod in range(3):
            name = f"{stem}_lod{lod}.fbx"
            rec = doors["files"].get(name)
            if not isinstance(rec, dict) or sha256(PANELS / name) != rec.get("sha256"):
                raise SystemExit(f"{PANELS / name}: missing or not the file doors.json pins")
    return doors


def wreck_builder():
    """Codex's wreck_import with its folder pointed at ours. Its modules read combat_import.FOLDER when they are imported, so
    the folder is set before wreck_char and wreck_import load (a fresh commandlet: neither is loaded yet)."""
    if COURT_TOOLS not in sys.path:
        sys.path.insert(0, COURT_TOOLS)
    for name in ("wreck_import", "wreck_char"):
        if name in sys.modules:
            raise SystemExit(f"{name} is already loaded: run this script in a fresh editor process")
    import combat_import
    combat_import.FOLDER = FOLDER
    import wreck_import
    if wreck_import.PANELS != FOLDER + "/Wreck13/Doors" or wreck_import.wreck_char.PATH != FOLDER + "/Wreck13/M_Wreck13Char":
        raise SystemExit(f"Codex's builder did not take the folder {FOLDER}: {wreck_import.PANELS}")
    return wreck_import


def install_wrecks():
    wreck = wreck_builder()
    wreck.run(WRECKS)                 # the 48 Wreck13 parts with M_Wreck13Char (an empty project's install)
    wreck.run(WRECKS, doors=ASH)      # the six LTV wreck carriers and 72 panels
    wreck.run(WRECKS, verify=True, doors=ASH)
    log(f"Wreck13 kit and wreck doors in {FOLDER}/Wreck13")


def import_file(path, folder, name):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=str(path), destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, unreal.StaticMesh)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} static meshes, expected 1")
    return found[0]


def hull_turret_cm(unit, pose):
    path = f"{VEHICLES}/SM_{unit}_Hull" + ("" if pose == "intact" else "_Damaged")
    hull = unreal.load_asset(path)
    sock = hull.find_socket("Turret") if hull else None
    if not sock:
        raise SystemExit(f"{path} has no Turret socket: run setup_vehicles_r13.py first")
    p = sock.get_editor_property("relative_location")
    return (p.x, p.y, p.z)


def import_driving(doors):
    materials = {}
    for unit in ltv_doors_table.UNITS:
        path = f"{VEHICLES}/Run13/M_Vehicle_{unit.split('_')[0]}"
        mat = unreal.load_asset(path)
        if not isinstance(mat, unreal.MaterialInterface):
            raise SystemExit(f"{path} is missing: run setup_vehicles_r13.py first")
        materials[unit] = mat
    if eal.does_directory_exist(STAGING) and not eal.delete_directory(STAGING):
        raise SystemExit(f"cannot clear {STAGING}")
    staged = []
    try:
        for name, stem, unit in driving_groups():
            mesh = import_file(PANELS / f"{stem}_lod0.fbx", STAGING, name)
            for lod in (1, 2):
                if mesh_tools.import_lod(mesh, lod, str(PANELS / f"{stem}_lod{lod}.fbx")) != lod:
                    raise SystemExit(f"{name}: LOD {lod} was not imported")
            nanite = mesh.get_editor_property("nanite_settings")
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
            mesh_tools.set_lod_screen_sizes(mesh, list(LOD_SCREEN_SIZES))
            mesh_tools.remove_collisions(mesh)
            for lod in range(mesh_tools.get_lod_count(mesh)):
                b = mesh_tools.get_lod_build_settings(mesh, lod)
                b.set_editor_property("generate_lightmap_u_vs", False)
                b.set_editor_property("use_full_precision_u_vs", True)   # the run-13 wheel axles ride in UV1/UV2 (#634)
                mesh_tools.set_lod_build_settings(mesh, lod, b)
            slots = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
            if not slots or any(s.rstrip("0123456789_.") != "ltv_vehicle" for s in slots):
                raise SystemExit(f"{name}: material slots {slots}, expected ltv_vehicle only")
            for i in range(len(slots)):
                mesh.set_material(i, materials[unit])
            if name.endswith("_carrier"):
                pose = "intact" if "_intact_" in name else "damaged"
                at = hull_turret_cm(unit, pose)
                want = doors["mounts"][f"{unit}_{pose}"]["turret_cm"]
                if max(abs(a - b) for a, b in zip(at, want)) > TURRET_AGREE_CM:
                    raise SystemExit(f"{name}: the hull's Turret socket {at} is not doors.json's turret_cm {want}")
                sock = unreal.StaticMeshSocket(mesh)
                sock.set_editor_property("socket_name", "Turret")
                sock.set_editor_property("relative_location", unreal.Vector(*at))
                mesh.add_socket(sock)
            tris = mesh.get_static_mesh_description(0).get_triangle_count()
            want_tris = doors["files"][f"{stem}_lod0.fbx"]["triangles"]
            if tris != want_tris:
                raise SystemExit(f"{name}: {tris} LOD0 triangles, doors.json says {want_tris}")
            eal.save_loaded_asset(mesh)
            staged.append(name)
            log(f"{name}: {tris} triangles, {mesh.get_num_lods()} LODs")
    except BaseException:  # SystemExit too: leave the old meshes and nothing half-imported behind
        eal.delete_directory(STAGING)
        raise
    # The importer made a material per slot of each file: ours are on every slot now, so those go before the move. Listing the
    # folder is safe here (unlike a shared destination, #745): STAGING was emptied above and holds only this run's imports, and
    # the LOD1/2 imports (mesh_tools.import_lod) report no paths for the materials they may add.
    for path in eal.list_assets(STAGING, recursive=True):
        other = unreal.load_asset(path.split(".")[0])
        if isinstance(other, unreal.MaterialInterface):
            eal.delete_asset(path.split(".")[0])
    for name in staged:
        final = f"{DRIVE}/{name}"
        if eal.does_asset_exist(final) and not eal.delete_asset(final):
            raise SystemExit(f"cannot replace {final}; the new import is in {STAGING}")
        if not eal.rename_asset(f"{STAGING}/{name}", final):
            raise SystemExit(f"cannot move {STAGING}/{name} to {final}")
    if not eal.delete_directory(STAGING):
        unreal.log_warning(f"CONTENTION ltv doors: cannot delete {STAGING} (empty after the move): remove it by hand")
    eal.save_directory(DRIVE, only_if_is_dirty=False, recursive=True)
    log(f"{len(staged)} driving meshes in {DRIVE}")


def main():
    if PART not in ("all", "wreck", "driving"):
        raise SystemExit(f"CONTENTION_LTV_DOORS_PART={PART!r}: expected all, wreck or driving")
    doors = check_sources()
    if PART in ("all", "wreck"):
        install_wrecks()
    if PART in ("all", "driving"):
        import_driving(doors)
    # The reimport put the bent doors back on their stock material: Codex's folded finish (#1164, setup_ltv_crease.py) goes back
    # on if it was built. Imported here, after install_wrecks: its modules load wreck_char, which wreck_builder must load first.
    # The doors are imported and saved by now, and stock is a whole state, so a relink failure is logged, not raised: the bent
    # doors keep their stock material, and Contention.Units.LtvDoors.Crease fails until setup_ltv_crease.py assign runs.
    try:
        import setup_ltv_crease  # noqa: E402  (this folder)
        setup_ltv_crease.relink()
    except (Exception, SystemExit) as e:
        unreal.log_error(f"CONTENTION ltv doors: folds not put back ({e}): the bent doors keep their stock material; "
                         "run setup_ltv_crease.py with CONTENTION_CREASE_PART=assign")
    # The reimport also put the driving doors back on the hulls' screen sizes: the radius-scaled ones go back on (#1174,
    # CLOSED_HULLS.md 4: "Reapply after a Run13 or door reimport"). Logged, not raised, like the folds: Contention.Units.LtvPaint.Assets
    # fails until setup_ltv_marks.py lods runs.
    if PART in ("all", "driving"):
        try:
            import setup_ltv_marks  # noqa: E402  (this folder)
            setup_ltv_marks.apply_lods()
        except (Exception, SystemExit) as e:
            unreal.log_error(f"CONTENTION ltv doors: door screen sizes not scaled ({e}): run setup_ltv_marks.py with "
                             "CONTENTION_MARKS_PART=lods")
    print(f"CONTENTION ltv doors ready ({PART})")


main()
