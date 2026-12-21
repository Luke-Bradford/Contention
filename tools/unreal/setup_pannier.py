"""Install Codex's turret stowage (#1250; tools/art/court/PANNIER.md, Pannier916Kit) for the battle's ADC tank.

Two of Codex's private packs in the main checkout's Saved/Court (found through git's common dir, so a lane worktree reads the same
packs; CONTENTION_PANNIER / CONTENTION_STEEL override them):
  Pannier916Kit   Art/SM_Pannier_{Cage,Load,Carrier}.fbx + .json, Art/pannier.json, Art/load.raw (the load's traced table);
                  Install/Content/Bench/Court/Pannier/*.uasset (Codex's own build, checked only)
  Steel907        Mesh/adc_mbt_Hull.raw, Mesh/adc_mbt_Turret.raw: the traced tables of the ADC tank's intact hull and turret meshes

Run headless from the repo root under the editor lock:
  set CONTENTION_PANNIER_CHECK=1   (change nothing: check what an earlier run wrote against the packs)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_pannier.py"

Every file is checked before anything is deleted: the three FBXs and load.raw against tools/art/court/pannier_release.json (and
Art/pannier.json and each mesh's own json against it), the six Install packages against pannier_install.json, the two Steel907
tables against steel_release.json, and this project's own SM_adc_mbt_Hull and SM_adc_mbt_Turret against the source hashes
steel_release.json pins (so the traced tables are the meshes the battle draws).

Writes (Content/ lives in Perforce, never git), in /Game/Units/Vehicles/Combat/Plates (ContentionPlates::Folder):
  SM_Pannier_Carrier, SM_Pannier_Cage, SM_Pannier_Load   Codex's FBXs (kit frame, the presenter turns them -90 degrees), LOD0 only,
      no collision, no Nanite (ContentionPlates::MeshPath)
  M_Pannier_Carrier, M_Pannier_Cage, M_Pannier_Load      Codex's finish with his Pannier code (the load's masked cut and its slump in
      world position offset), built by his own pannier_import.create with its folder set to ours
and copies the three traced tables, byte for byte, to Content/Units/Vehicles/Combat/Plates/Pannier (ContentionPlates::PannierTableDir;
plain files the battle view reads once). Nothing references the meshes (the battle view loads them by path) and only the meshes
reference the materials, so the deletes null nothing (the editor's delete is a force delete). Without them, or without the tables,
the battle keeps the rail and rack (ContentionBattleView: FVehicleArt::bPannier).

Codex's modules are loaded as private instances and never edited; his run()/install() (which want a blank private project) are not
called: install()'s checks are repeated here, then create() builds into our folder.
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")

FOLDER = "/Game/Units/Vehicles/Combat/Plates"         # ContentionPlates::Folder
TABLE_DIR = "Units/Vehicles/Combat/Plates/Pannier"    # ContentionPlates::PannierTableDir, under Content
SOIL = "/Game/Environment/Vale/T_Ground112_Color"     # ardent_import.finish's texture
KINDS = ("Cage", "Load", "Carrier")                   # pannier_import.install: zip(("Cage", "Load", "Carrier"), release["meshes"])
# The traced tables: (pack, file in the pack, file in Content, release json, the key its sha256 is under).
TABLES = (
    ("pannier", "Art/load.raw", "load.raw", "pannier_release.json", "surface"),
    ("steel", "Mesh/adc_mbt_Hull.raw", "adc_mbt_Hull.raw", "steel_release.json", "Mesh/adc_mbt_Hull.raw"),
    ("steel", "Mesh/adc_mbt_Turret.raw", "adc_mbt_Turret.raw", "steel_release.json", "Mesh/adc_mbt_Turret.raw"),
)
# The battle's own meshes the Steel907 tables were cut from (steel_release.json source_content_sha256, paths under Content).
SOURCES = ("Units/Vehicles/SM_adc_mbt_Hull.uasset", "Units/Vehicles/SM_adc_mbt_Turret.uasset")
PACKS = {"pannier": ("Saved/Court/Pannier916Kit", "CONTENTION_PANNIER"), "steel": ("Saved/Court/Steel907", "CONTENTION_STEEL")}

eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet


def log(text):
    unreal.log(f"CONTENTION pannier: {text}")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def court_json(name):
    with open(os.path.join(COURT, name), encoding="utf-8") as f:
        return json.load(f)


def content_dir():
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())).resolve()


def safe_name(name, where):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./\-]*", name) or ".." in name:
        raise SystemExit(f"{where}: {name!r} is not a file in the pack")
    return name


def check_packs():
    """Every pinned file; returns (pannier pack, steel pack, the mesh tasks [(kind, fbx, row)]). Raises before anything is written."""
    packs = {k: Path(os.environ.get(env) or main_checkout() / path) for k, (path, env) in PACKS.items()}
    pannier, steel = packs["pannier"], packs["steel"]
    release = court_json("pannier_release.json")
    art = pannier / "Art"
    if release != json.loads((art / "pannier.json").read_bytes()):
        raise SystemExit(f"{art}/pannier.json is not tools/art/court/pannier_release.json")
    rows = release.get("meshes")
    if not isinstance(rows, list) or len(rows) != len(KINDS):
        raise SystemExit("pannier_release.json: expected three meshes")
    tasks = []
    for kind, row in zip(KINDS, rows, strict=True):
        name = "SM_Pannier_" + kind
        fbx = art / (name + ".fbx")
        if row.get("name") != name:
            raise SystemExit(f"pannier_release.json: {row.get('name')!r} where {name} was expected")
        if row != json.loads(fbx.with_suffix(".json").read_bytes()):
            raise SystemExit(f"{fbx.with_suffix('.json')} differs from pannier_release.json")
        if sha256(fbx) != row.get("sha256"):
            raise SystemExit(f"{fbx}: sha256 {sha256(fbx)} is not the release's {row.get('sha256')}")
        if row.get("unit") != "adc_mbt" or row.get("local_yaw_deg") != -90:
            raise SystemExit(f"{name}: unit {row.get('unit')!r} yaw {row.get('local_yaw_deg')!r}, expected adc_mbt and -90")
        if not isinstance(row.get("triangles"), int) or row["triangles"] <= 0:
            raise SystemExit(f"{name}: triangles {row.get('triangles')!r}")
        tasks.append((kind, fbx, row))
    for name, pin in court_json("pannier_install.json").items():
        path = pannier / safe_name(name, "pannier_install.json")
        if not path.is_file() or sha256(path) != pin:
            raise SystemExit(f"{path}: missing or not pannier_install.json's {pin}")
    steel_release = court_json("steel_release.json")
    pins = {"pannier_release.json": release, "steel_release.json": steel_release["sha256"]}
    for pack, src, _, release_name, key in TABLES:
        path = packs[pack] / src
        pin = pins[release_name].get(key)
        if not path.is_file() or sha256(path) != pin:
            raise SystemExit(f"{path}: missing or not {release_name}'s {key} {pin}")
    content = content_dir()
    for src in SOURCES:
        pin = steel_release["source_content_sha256"].get(src)
        if sha256(content / src) != pin:
            raise SystemExit(f"Content/{src} is not the mesh Steel907's tables were cut from (sha256 {pin}): the traced steel would "
                             "not be what the battle draws")
    return pannier, steel, tasks


def private(name, file):
    """One of Codex's modules as a private instance (not in sys.modules under its own name)."""
    for path in (COURT, HERE):
        if path not in sys.path:
            sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location(name, os.path.join(COURT, file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(tasks):
    if not isinstance(unreal.load_asset(SOIL), unreal.Texture):
        raise SystemExit(f"{SOIL} is missing: run import_vale_ground.py first")
    pannier_import = private("codex_pannier_import", "pannier_import.py")
    # create() builds every asset in its module's DEST; this instance is private (not in sys.modules), so no one else sees it.
    pannier_import.DEST = FOLDER
    for kind in KINDS:
        for prefix in ("SM_", "M_"):
            path = f"{FOLDER}/{prefix}Pannier_{kind}"
            if eal.does_asset_exist(path) and not eal.delete_asset(path):
                raise SystemExit(f"cannot delete {path}")
    pannier_import.create([(kind, fbx, pannier_import.rules.check_record(row)) for kind, fbx, row in tasks], eal)
    for kind in KINDS:
        mesh = unreal.load_asset(f"{FOLDER}/SM_Pannier_{kind}")
        if not isinstance(mesh, unreal.StaticMesh):
            raise SystemExit(f"{FOLDER}/SM_Pannier_{kind} did not import as a static mesh")
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.enabled:
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        mesh_tools.remove_collisions(mesh)
        if not eal.save_loaded_asset(mesh, False):
            raise SystemExit(f"cannot save SM_Pannier_{kind}")


def copy_tables(packs):
    out = content_dir() / TABLE_DIR
    out.mkdir(parents=True, exist_ok=True)
    for pack, src, dst, _, _ in TABLES:
        shutil.copyfile(packs[pack] / src, out / dst)


def check_tables(packs):
    out = content_dir() / TABLE_DIR
    for pack, src, dst, _, _ in TABLES:
        if not (out / dst).is_file() or sha256(out / dst) != sha256(packs[pack] / src):
            raise SystemExit(f"{out / dst}: missing or not the pack's {src}")
        log(f"{dst}: {(out / dst).stat().st_size} bytes, the pack's")


def check_mesh(kind, row):
    name = f"SM_Pannier_{kind}"
    mesh = unreal.load_asset(f"{FOLDER}/{name}")
    mat = unreal.load_asset(f"{FOLDER}/M_Pannier_{kind}")
    if not isinstance(mesh, unreal.StaticMesh) or not isinstance(mat, unreal.Material):
        raise SystemExit(f"{FOLDER}/{name} or its material is missing")
    tris = mesh.get_static_mesh_description(0).get_triangle_count()
    if tris != row["triangles"]:
        raise SystemExit(f"{name}: {tris} triangles, the pack says {row['triangles']}")
    slots = [s.material_interface for s in mesh.static_materials]
    if len(slots) != 1 or not slots[0] or slots[0].get_path_name() != mat.get_path_name():
        raise SystemExit(f"{name}: materials {slots}, expected {mat.get_path_name()} only")
    if not mat.get_editor_property("used_with_instanced_static_meshes"):
        raise SystemExit(f"{mat.get_name()} is not set for instanced meshes")
    masked = mat.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_MASKED
    if masked != (kind == "Load"):
        raise SystemExit(f"{mat.get_name()}: masked {masked}; only the load is (its tear)")
    if not mesh_tools.has_vertex_colors(mesh):
        raise SystemExit(f"{name}: lost its vertex paint on import")
    if mesh.get_editor_property("nanite_settings").enabled:
        raise SystemExit(f"{name}: Nanite is on")
    if mesh_tools.get_simple_collision_count(mesh) != 0:
        raise SystemExit(f"{name}: has collision")
    b = mesh.get_bounding_box()
    log(f"{name}: {tris} triangles on {mat.get_name()}, bounds cm ({b.min.x:.1f}, {b.min.y:.1f}, {b.min.z:.1f}) to "
        f"({b.max.x:.1f}, {b.max.y:.1f}, {b.max.z:.1f})")


def main():
    pannier, steel, tasks = check_packs()
    packs = {"pannier": pannier, "steel": steel}
    if os.environ.get("CONTENTION_PANNIER_CHECK") != "1":
        build(tasks)
        copy_tables(packs)
    for kind, _, row in tasks:
        check_mesh(kind, row)
    check_tables(packs)
    # The rail and rack they stand in for (the Keel recheck, #1236: the cage rides a thrown top in the rack's place).
    for old in ("SM_Ardent_Rail", "SM_Ardent_Rack"):
        mesh = unreal.load_asset(f"{FOLDER}/{old}")
        if isinstance(mesh, unreal.StaticMesh):
            b = mesh.get_bounding_box()
            log(f"{old} (replaced): bounds cm ({b.min.x:.1f}, {b.min.y:.1f}, {b.min.z:.1f}) to ({b.max.x:.1f}, {b.max.y:.1f}, "
                f"{b.max.z:.1f})")
    for kind in KINDS:
        stats = unreal.MaterialEditingLibrary.get_statistics(unreal.load_asset(f"{FOLDER}/M_Pannier_{kind}"))
        if stats.num_pixel_shader_instructions <= 0:
            log(f"M_Pannier_{kind}: shader statistics n/a (no compiled shaders in this process; run without -nullrhi)")
            continue
        log(f"M_Pannier_{kind}: {stats.num_vertex_shader_instructions} vertex and {stats.num_pixel_shader_instructions} pixel shader "
            f"instructions, {stats.num_samplers} samplers")
    print(f"CONTENTION pannier ready (3 meshes in {FOLDER}, 3 tables in Content/{TABLE_DIR})")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION pannier: FAILED: {e}")
        raise
