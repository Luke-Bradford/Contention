"""Install Codex's Ardent916 close-camera fittings (#1175, #1167; tools/art/court/BREW.md "Ardent at close range") for the battle's tank.

Run headless from the repo root under the editor lock:
  set CONTENTION_ARDENT916=<folder>   (Codex's private Ardent916 pack; default: Saved/Court/Ardent916 in the main checkout, found
                                       through git's common dir so a lane worktree reads the same pack)
  set CONTENTION_FITTINGS_CHECK=1     (change nothing: load what an earlier run wrote and check it against the pack)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_ardent_fittings.py"

Writes (Content/ lives in Perforce, never git); a build run deletes and rebuilds exactly these:
  /Game/Units/Vehicles/Combat/Fittings/SM_<unit>_Fitting_<Hull|Turret>   one mesh per fittings.json row
                                                                         (ContentionFittings::MeshPath): Codex's FBX with its linear
                                                                         vertex paint, kit frame (faces +Y, the presenter turns it
                                                                         -90 degrees), no collision, no Nanite, LOD0 only
  /Game/Units/Vehicles/Combat/Fittings/M_VehicleFittings                 their material (ContentionFittings::MaterialPath)
Only the meshes reference the material and nothing references the meshes (the battle view loads them by path at run time), so
deleting them nulls nothing (the editor's delete is a force delete). A build that fails after the delete leaves no fittings: the
battle view then draws the tanks without them, as before this binding.

The meshes go through Codex's own importer (tools/art/court/vale_hauler_import.py import_part, the one its ardent_import.py uses;
loaded as a private module, never edited), into the lane's own folder: nothing under /Game/Bench is touched. A folder other than
/Game/Units/Vehicles keeps import_part's import yaw at 0, so the mesh stays in the kit frame the pack's local_yaw_deg (-90) is for.
Every file is checked against tools/art/court/ardent_release.json first, before anything is deleted.

The material is the study's equipment finish (tools/art/court/brew_study.py, M_Equipment: the vertex paint times the Vale soil scan
T_Ground112_Color, gained 3.44; roughness 0.89, specular 0.11), sampled on the FBX's own metre UVs (BREW.md: the study's projection is
its own), plus M_Vehicle's Burnt parameter (ContentionUnitArt::VehicleBurntParam), which the battle view sets on a wreck: the fittings
go soot dark with the body they sit on. Codex owns the look; this is the engine side's stand-in for the char.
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

FOLDER = "/Game/Units/Vehicles/Combat/Fittings"    # ContentionFittings::Folder
MATERIAL = "M_VehicleFittings"                     # ContentionFittings::MaterialPath
RELEASE = os.path.join(COURT, "ardent_release.json")
PACK_PATH = "Saved/Court/Ardent916"                # ardent_release.json "path"
KIT_YAW_DEG = -90                                  # ContentionUnitArt::WreckKitYawDeg: the pack's local_yaw_deg
ATTACH = ("Hull", "Turret")                        # ContentionFittings::EPart, in order
REQUIRED = ("name", "attach", "unit", "sha256", "triangles", "local_yaw_deg")  # the record keys this script reads
SOIL = "/Game/Environment/Vale/T_Ground112_Color"
# brew_study.py M_Equipment: grade = paint * soil; gain 3.44; roughness .89, specular .11 (the equipment branch).
GAIN = 3.44
ROUGHNESS = 0.89
SPECULAR = 0.11
# The wreck: soot over the paint, keeping a trace of the soil scan's grain (M_Vehicle's burnt soot is 0.014-0.06).
FINISH_HLSL = r"""
float3 fresh = Paint * Soil * Gain;
float3 soot = Soil * 0.12;
float b = saturate(Burnt);
return float4(lerp(fresh, soot, b), lerp(Rough, 0.92, b));
"""

eal = unreal.EditorAssetLibrary
assets = unreal.AssetToolsHelpers.get_asset_tools()
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git, or when git's
    common dir is not a .git folder (a bare repo or a custom git dir)."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def source():
    """The pack: CONTENTION_ARDENT916, else Saved/Court/Ardent916 in the main checkout. Read when run, not at import."""
    return Path(os.environ.get("CONTENTION_ARDENT916") or main_checkout() / PACK_PATH)


def log(text):
    unreal.log(f"CONTENTION ardent fittings: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def asset_name(row):
    """SM_<unit>_Fitting_<attach>: ContentionFittings::MeshPath's name for the row's unit and part."""
    return f"SM_{row['unit']}_Fitting_{row['attach']}"


def check_pack(folder):
    """Every file against ardent_release.json and every row against its own json; returns the rows, checked. Raises before
    anything is written."""
    with open(RELEASE, encoding="utf-8") as f:
        release = json.load(f)
    if release.get("path") != PACK_PATH:
        raise SystemExit(f"{RELEASE}: path {release.get('path')!r}, expected {PACK_PATH!r}")
    if not isinstance(release.get("sha256"), dict) or not release["sha256"]:
        raise SystemExit(f"{RELEASE}: no sha256 table")
    for name, pin in release["sha256"].items():
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*", name) or ".." in name:
            raise SystemExit(f"{RELEASE}: {name!r} is not a file name in the pack")
        path = folder / name
        if not path.is_file():
            raise SystemExit(f"{path} not found: set CONTENTION_ARDENT916 to Codex's Ardent916 pack")
        got = sha256(path)
        if got != pin:
            raise SystemExit(f"{path}: sha256 {got} is not ardent_release.json's {pin}")
    rows = json.loads((folder / "fittings.json").read_bytes())
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise SystemExit("fittings.json is not a list of records")
    for row in rows:
        missing = [k for k in REQUIRED if k not in row]
        if missing:
            raise SystemExit(f"fittings.json record {row.get('name')!r} lacks {missing}")
        # The name becomes a file name and an asset name: an identifier only, never a path.
        if not isinstance(row["name"], str) or not re.fullmatch(r"[A-Za-z0-9_]+", row["name"]):
            raise SystemExit(f"fittings.json name {row['name']!r} is not an identifier")
        if not isinstance(row["attach"], str):
            raise SystemExit(f"{row['name']}: attach {row['attach']!r} is not a part name")
        if not isinstance(row["triangles"], int) or isinstance(row["triangles"], bool) or row["triangles"] <= 0:
            raise SystemExit(f"{row['name']}: triangles {row['triangles']!r} is not a positive integer")
    if sorted(r.get("attach") for r in rows) != sorted(ATTACH):
        raise SystemExit(f"fittings.json attaches {[r.get('attach') for r in rows]}, expected one each of {list(ATTACH)}")
    for row in rows:
        name = row["name"]
        if row != json.loads((folder / f"{name}.json").read_bytes()):
            raise SystemExit(f"{name}: fittings.json and {name}.json differ")
        if row["sha256"] != release["sha256"].get(f"{name}.fbx"):
            raise SystemExit(f"{name}: its record's sha256 is not the released FBX's")
        if row.get("local_yaw_deg") != KIT_YAW_DEG:
            raise SystemExit(f"{name}: local_yaw_deg {row.get('local_yaw_deg')}, the presenter turns kit meshes {KIT_YAW_DEG}")
        if not isinstance(row["unit"], str) or not re.fullmatch(r"[a-z0-9_]+", row["unit"]):
            raise SystemExit(f"{name}: unit {row.get('unit')!r} is not an asset id (lower case, digits, underscores)")
        rules.check_record(row)
    return rows


def importer():
    """Codex's vale_hauler_import as a private instance (not in sys.modules): only import_part is used."""
    for path in (COURT, HERE):
        if path not in sys.path:
            sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location("codex_vale_hauler_import", os.path.join(COURT, "vale_hauler_import.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_material(soil):
    mat = assets.create_asset(MATERIAL, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        raise SystemExit(f"cannot create {FOLDER}/{MATERIAL}")
    mel = unreal.MaterialEditingLibrary

    def node(kind, x, y, **settings):
        e = mel.create_material_expression(mat, kind, x, y)
        for k, v in settings.items():
            e.set_editor_property(k, v)
        return e

    paint = node(unreal.MaterialExpressionVertexColor, -900, -200)
    sample = node(unreal.MaterialExpressionTextureSample, -900, 0, texture=soil)
    gain = node(unreal.MaterialExpressionConstant, -900, 250, r=GAIN)
    rough = node(unreal.MaterialExpressionConstant, -900, 350, r=ROUGHNESS)
    burnt = node(unreal.MaterialExpressionScalarParameter, -900, 450, parameter_name="Burnt", default_value=0.0)
    finish = node(unreal.MaterialExpressionCustom, -500, 0, code=FINISH_HLSL,
                  output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4, description="Fittings finish")
    pins = []
    for key in ("Paint", "Soil", "Gain", "Rough", "Burnt"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    finish.set_editor_property("inputs", pins)
    for src, port, key in ((paint, "", "Paint"), (sample, "RGB", "Soil"), (gain, "", "Gain"), (rough, "", "Rough"),
                           (burnt, "", "Burnt")):
        if not mel.connect_material_expressions(src, port, finish, key):
            raise SystemExit(f"cannot wire {key}")
    for rgb, prop in ((True, unreal.MaterialProperty.MP_BASE_COLOR), (False, unreal.MaterialProperty.MP_ROUGHNESS)):
        mask = node(unreal.MaterialExpressionComponentMask, -250, 0 if rgb else 200, r=rgb, g=rgb, b=rgb, a=not rgb)
        if not mel.connect_material_expressions(finish, "", mask, ""):
            raise SystemExit("cannot wire the finish mask")
        if not mel.connect_material_property(mask, "", prop):
            raise SystemExit(f"cannot wire {prop}")
    spec = node(unreal.MaterialExpressionConstant, -250, 400, r=SPECULAR)
    if not mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR):
        raise SystemExit("cannot wire specular")
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise SystemExit(f"cannot save {FOLDER}/{MATERIAL}")
    return mat


def check_mesh(mesh, row, mat):
    """What the battle view relies on: the triangles, the one slot on our material, the paint, no Nanite, no collision."""
    name = asset_name(row)
    if not isinstance(mesh, unreal.StaticMesh):
        raise SystemExit(f"{FOLDER}/{name} is missing")
    tris = mesh.get_static_mesh_description(0).get_triangle_count()
    if tris != row["triangles"]:
        raise SystemExit(f"{name}: {tris} triangles, the pack says {row['triangles']}")
    slots = [s.material_interface for s in mesh.static_materials]
    if len(slots) != 1 or not slots[0] or slots[0].get_path_name() != mat.get_path_name():
        raise SystemExit(f"{name}: materials {slots}, expected {mat.get_path_name()} only")
    if not mesh_tools.has_vertex_colors(mesh):
        raise SystemExit(f"{name}: lost its vertex paint on import")
    if mesh.get_editor_property("nanite_settings").enabled:
        raise SystemExit(f"{name}: Nanite is on")
    if mesh_tools.get_simple_collision_count(mesh) != 0:
        raise SystemExit(f"{name}: has collision")
    b = mesh.get_bounding_box()
    log(f"{name}: {tris} triangles, {mesh.get_num_lods()} LOD(s), bounds cm ({b.min.x:.1f}, {b.min.y:.1f}, {b.min.z:.1f}) to "
        f"({b.max.x:.1f}, {b.max.y:.1f}, {b.max.z:.1f})")


def build(rows):
    # Everything the build reads is found before the first delete: the soil scan and Codex's importer (the pack was checked).
    soil = unreal.load_asset(SOIL)
    if not isinstance(soil, unreal.Texture):
        raise SystemExit(f"{SOIL} is missing: run import_vale_ground.py first")
    codex = importer()
    folder = source()
    for row in rows:
        path = f"{FOLDER}/{asset_name(row)}"
        if eal.does_asset_exist(path) and not eal.delete_asset(path):
            raise SystemExit(f"cannot delete {path}")
    if eal.does_asset_exist(f"{FOLDER}/{MATERIAL}") and not eal.delete_asset(f"{FOLDER}/{MATERIAL}"):
        raise SystemExit(f"cannot delete {FOLDER}/{MATERIAL}")
    mat = make_material(soil)
    for row in rows:
        record = dict(rules.check_record(row), name=asset_name(row))
        actual = codex.import_part(folder / f"{row['name']}.fbx", record, mat, FOLDER)
        if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
            raise SystemExit(f"unexpected import of {row['name']}: {actual}")
        mesh = unreal.load_asset(f"{FOLDER}/{asset_name(row)}")
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.enabled:
            nanite.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", nanite)
        mesh_tools.remove_collisions(mesh)
        if not eal.save_loaded_asset(mesh, False):
            raise SystemExit(f"cannot save {asset_name(row)}")
    return mat


def main():
    rows = check_pack(source())
    if os.environ.get("CONTENTION_FITTINGS_CHECK") == "1":
        mat = unreal.load_asset(f"{FOLDER}/{MATERIAL}")
        if not isinstance(mat, unreal.Material):
            raise SystemExit(f"{FOLDER}/{MATERIAL} is missing")
    else:
        mat = build(rows)
    for row in rows:
        check_mesh(unreal.load_asset(f"{FOLDER}/{asset_name(row)}"), row, mat)
    print(f"CONTENTION ardent fittings ready ({len(rows)} meshes in {FOLDER})")


if __name__ == "__main__":
    main()
