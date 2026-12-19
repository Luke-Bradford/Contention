"""Install Codex's moving Ardent plates (#1187; tools/art/court/ARDENT.md, SPUR.md) for the battle's ADC tank.

Two kits, both Codex's private packs in the main checkout's Saved/Court (found through git's common dir, so a lane worktree reads
the same packs; CONTENTION_ARDENT_DAMAGE / CONTENTION_SPUR override them):
  ArdentDamage916   SM_Ardent_Rail (the hull carrier), SM_Ardent_Rack (the turret stowage), SM_Ardent_Plate (one side plate)
  Spur916Kit        SM_Spur_Deep, SM_Spur_Lift, SM_Spur_Fold (Codex's shorter plates, on the same rail, rack and plate material)

Run headless from the repo root under the editor lock:
  set CONTENTION_PLATES_CHECK=1   (change nothing: load what an earlier run wrote and check it against the packs)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_ardent_plates.py"

Writes (Content/ lives in Perforce, never git); a build run deletes and rebuilds exactly these, in /Game/Units/Vehicles/Combat/Plates
(ContentionPlates::Folder):
  SM_Ardent_Rail, SM_Ardent_Rack, SM_Ardent_Plate, SM_Spur_Deep, SM_Spur_Lift, SM_Spur_Fold   Codex's FBXs with their vertex paint,
      kit frame (the presenter turns them -90 degrees), LOD0 only, no collision, no Nanite (ContentionPlates::MeshPath)
  M_Ardent_Rail, M_Ardent_Rack, M_Ardent_Plate   Codex's finish (ardent_import.py finish(): six per-instance floats, the Vale soil
      scan; the plate's masked opening), built by his own function with its folder set to ours
Nothing references the meshes (the battle view loads them by path at run time) and only the meshes reference the materials, so the
deletes null nothing (the editor's delete is a force delete). A build that fails after the delete leaves no plates: the battle view
then keeps #1175's fixed fittings on the tank (Contention.Plates falls back to them when a mesh is missing).

Codex's importers are loaded as private modules and never edited: ardent_import.finish for the materials and
vale_hauler_import.import_part for the meshes (what ardent_import.run and spur_import.run call), into our own folder: nothing under
/Game/Bench is touched, and their run() functions (which want a blank private project) are not called; this script repeats their
checks instead. Every file of both packs is checked against tools/art/court/ardent_damage.json and spur_release.json first, and each
parts.json row against its own json, before anything is deleted.
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")
sys.path.insert(0, HERE)
import asset_import_rules as rules  # noqa: E402  (this folder)

FOLDER = "/Game/Units/Vehicles/Combat/Plates"      # ContentionPlates::Folder
SOIL = "/Game/Environment/Vale/T_Ground112_Color"  # ardent_import.finish's texture
KIT_YAW_DEG = -90                                  # ContentionUnitArt::WreckKitYawDeg: every row's local_yaw_deg
# Each kit: its pack folder (main checkout), the override, the release json, and the mesh names in ContentionPlates::EMesh order.
KITS = (
    ("Saved/Court/ArdentDamage916", "CONTENTION_ARDENT_DAMAGE", "ardent_damage.json",
     ("SM_Ardent_Rail", "SM_Ardent_Rack", "SM_Ardent_Plate")),
    ("Saved/Court/Spur916Kit", "CONTENTION_SPUR", "spur_release.json", ("SM_Spur_Deep", "SM_Spur_Lift", "SM_Spur_Fold")),
)
# ardent_import.run: `for row, lift in zip(rows, (0., 1.87, 1.24), strict=True)`: each part's finish lift (rail, rack, plate).
LIFTS = {"SM_Ardent_Rail": 0.0, "SM_Ardent_Rack": 1.87, "SM_Ardent_Plate": 1.24}
PLATE_MATERIAL = "M_Ardent_Plate"                  # spur_import.run: the Spur sheets wear the masked Ardent plate material
REQUIRED = ("name", "unit", "sha256", "triangles", "local_yaw_deg")  # the record keys this script reads

eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet (a deprecation warning)


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git, or when git's
    common dir is not a .git folder."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def log(text):
    unreal.log(f"CONTENTION ardent plates: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def material_name(mesh):
    """ardent_import.run: finish('M_' + name[3:]); the Spur meshes use the plate's."""
    return "M_" + mesh[3:] if mesh in LIFTS else PLATE_MATERIAL


def check_kit(pack, release_name, names):
    """Every pinned file of one kit, and each parts.json row against its own json; returns the rows by name. Raises before anything
    is written."""
    with open(os.path.join(COURT, release_name), encoding="utf-8") as f:
        release = json.load(f)
    if not isinstance(release, dict) or not release:
        raise SystemExit(f"{release_name}: no sha256 table")
    for name, pin in release.items():
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*", name) or ".." in name:
            raise SystemExit(f"{release_name}: {name!r} is not a file name in the pack")
        path = pack / name
        if not path.is_file():
            raise SystemExit(f"{path} not found: Codex's pack is not at {pack}")
        got = sha256(path)
        if got != pin:
            raise SystemExit(f"{path}: sha256 {got} is not {release_name}'s {pin}")
    rows = json.loads((pack / "parts.json").read_bytes())
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise SystemExit(f"{pack}/parts.json is not a list of records")
    for row in rows:
        missing = [k for k in REQUIRED if k not in row]
        if missing:
            raise SystemExit(f"{pack}/parts.json record {row.get('name')!r} lacks {missing}")
        if not isinstance(row["name"], str) or not re.fullmatch(r"[A-Za-z0-9_]+", row["name"]):
            raise SystemExit(f"{pack}/parts.json name {row['name']!r} is not an identifier")
        if not isinstance(row["triangles"], int) or isinstance(row["triangles"], bool) or row["triangles"] <= 0:
            raise SystemExit(f"{row['name']}: triangles {row['triangles']!r} is not a positive integer")
    if sorted(r["name"] for r in rows) != sorted(names):
        raise SystemExit(f"{pack}/parts.json has {[r['name'] for r in rows]}, expected {list(names)}")
    for row in rows:
        name = row["name"]
        if row != json.loads((pack / f"{name}.json").read_bytes()):
            raise SystemExit(f"{name}: parts.json and {name}.json differ")
        if row["sha256"] != release.get(f"{name}.fbx"):
            raise SystemExit(f"{name}: its record's sha256 is not the released FBX's")
        if row["local_yaw_deg"] != KIT_YAW_DEG:
            raise SystemExit(f"{name}: local_yaw_deg {row['local_yaw_deg']}, the presenter turns kit meshes {KIT_YAW_DEG}")
        if row["unit"] != "adc_mbt":
            raise SystemExit(f"{name}: unit {row['unit']!r}, the kit is for adc_mbt (ContentionPlates::HasKit)")
        rules.check_record(row)
    return {row["name"]: row for row in rows}


def packs():
    """[(pack folder, rows by name)] for both kits, checked."""
    out = []
    for path, env, release, names in KITS:
        pack = Path(os.environ.get(env) or main_checkout() / path)
        out.append((pack, check_kit(pack, release, names)))
    return out


def private(name, file):
    """One of Codex's modules as a private instance (not in sys.modules, so his own state is never shared)."""
    for path in (COURT, HERE):
        if path not in sys.path:
            sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location(name, os.path.join(COURT, file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_mesh(name, row, mat):
    """What the battle view relies on: the triangles, the one slot on its material (ISM-ready), the paint, no Nanite, no collision."""
    mesh = unreal.load_asset(f"{FOLDER}/{name}")
    if not isinstance(mesh, unreal.StaticMesh):
        raise SystemExit(f"{FOLDER}/{name} is missing")
    tris = mesh.get_static_mesh_description(0).get_triangle_count()
    if tris != row["triangles"]:
        raise SystemExit(f"{name}: {tris} triangles, the pack says {row['triangles']}")
    slots = [s.material_interface for s in mesh.static_materials]
    if len(slots) != 1 or not slots[0] or slots[0].get_path_name() != mat.get_path_name():
        raise SystemExit(f"{name}: materials {slots}, expected {mat.get_path_name()} only")
    if not mat.get_editor_property("used_with_instanced_static_meshes"):
        raise SystemExit(f"{mat.get_name()} is not set for instanced meshes")
    if not mesh_tools.has_vertex_colors(mesh):
        raise SystemExit(f"{name}: lost its vertex paint on import")
    if mesh.get_editor_property("nanite_settings").enabled:
        raise SystemExit(f"{name}: Nanite is on")
    if mesh_tools.get_simple_collision_count(mesh) != 0:
        raise SystemExit(f"{name}: has collision")
    b = mesh.get_bounding_box()
    log(f"{name}: {tris} triangles on {mat.get_name()}, bounds cm ({b.min.x:.1f}, {b.min.y:.1f}, {b.min.z:.1f}) to "
        f"({b.max.x:.1f}, {b.max.y:.1f}, {b.max.z:.1f})")


def build(kits):
    # Everything the build reads is found before the first delete: the soil scan and Codex's two modules (the packs were checked).
    if not isinstance(unreal.load_asset(SOIL), unreal.Texture):
        raise SystemExit(f"{SOIL} is missing: run import_vale_ground.py first")
    finish = private("codex_ardent_import", "ardent_import.py")
    hauler = private("codex_vale_hauler_import", "vale_hauler_import.py")
    finish.DEST = FOLDER  # finish() creates its material in its module's DEST
    names = [n for _, rows in kits for n in rows]
    for asset in names + sorted({material_name(n) for n in names}):
        path = f"{FOLDER}/{asset}"
        if eal.does_asset_exist(path) and not eal.delete_asset(path):
            raise SystemExit(f"cannot delete {path}")
    mats = {}
    for name, lift in LIFTS.items():
        mats[material_name(name)] = finish.finish(material_name(name), lift)
    for pack, rows in kits:
        for name, row in rows.items():
            mat = mats[material_name(name)]
            record = rules.check_record(row)
            actual = hauler.import_part(pack / f"{name}.fbx", record, mat, FOLDER)
            if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
                raise SystemExit(f"unexpected import of {name}: {actual}")
            mesh = unreal.load_asset(f"{FOLDER}/{name}")
            nanite = mesh.get_editor_property("nanite_settings")
            if nanite.enabled:
                nanite.set_editor_property("enabled", False)
                mesh.set_editor_property("nanite_settings", nanite)
            mesh_tools.remove_collisions(mesh)
            if not eal.save_loaded_asset(mesh, False):
                raise SystemExit(f"cannot save {name}")


def main():
    kits = packs()
    if os.environ.get("CONTENTION_PLATES_CHECK") != "1":
        build(kits)
    count = 0
    for _, rows in kits:
        for name, row in rows.items():
            mat = unreal.load_asset(f"{FOLDER}/{material_name(name)}")
            if not isinstance(mat, unreal.Material):
                raise SystemExit(f"{FOLDER}/{material_name(name)} is missing")
            check_mesh(name, row, mat)
            count += 1
    # The material cost the PR reports (#1187): the compiled shaders' instruction and sampler counts of each plate material.
    for mat_name in sorted({material_name(n) for _, rows in kits for n in rows}):
        stats = unreal.MaterialEditingLibrary.get_statistics(unreal.load_asset(f"{FOLDER}/{mat_name}"))
        if stats.num_pixel_shader_instructions <= 0:
            # A process without a renderer (-nullrhi) compiles no shaders: no counts to read, not a cost of zero.
            log(f"{mat_name}: shader statistics n/a (no compiled shaders in this process; run without -nullrhi)")
            continue
        log(f"{mat_name}: {stats.num_vertex_shader_instructions} vertex and {stats.num_pixel_shader_instructions} pixel shader "
            f"instructions, {stats.num_samplers} samplers")
    print(f"CONTENTION ardent plates ready ({count} meshes in {FOLDER})")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION ardent plates: FAILED: {e}")
        raise
