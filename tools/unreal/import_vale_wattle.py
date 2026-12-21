"""Import Codex's Wattle916Kit (#916 / PR #1222, tools/art/court/WATTLE.md) for a Brodek Vale-only trial (#1230).

Run headless under the editor lock, from the worktree:
  set CONTENTION_WATTLE=<folder>   (Codex's private delivery; default: Saved/Court/Wattle916Kit in the main checkout, found through
                                    git's common dir so a lane worktree reads the same delivery)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/import_vale_wattle.py"

Writes (Content/ lives in Perforce, never git), in place, so a re-run replaces the same assets:
  /Game/Environment/Vale/Wattle/M_ValeThorn       Codex's unchanged Thorn material (vale_thorn_import.py, vale_hauler_import.material
                                                  with two_sided=False): vertex colour, roughness .72, metallic 0, opaque, one-sided,
                                                  flagged for instanced meshes and Nanite
  /Game/Environment/Vale/Wattle/SM_hedge_<n>      the seven standing sections and three sheared ones, checked against their records
                                                  (size, pivot, slot, triangles), no collision, through the legacy FBX
                                                  importer as Codex's (WATTLE.md); Nanite on, as the dressing set's
                                                  (vale_wattle_rules.NANITE says why), keeping its area in the distance
                                                  (vale_wattle_rules.SHAPE_PRESERVATION)
and Saved/vale_wattle_import.json (what each imported mesh is). Nothing else is touched: the dressing set under
/Game/Environment/Dressing/Meshes keeps its own hedge meshes (every other map draws them), and Codex's Install/ uassets, whose
package paths are that shared set's, are only hash-checked (wattle_install.json), never copied. The delivery is checked against
tools/art/court/wattle_release.json and wattle_cut.json before anything is written.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import asset_import as api  # noqa: E402
import asset_import_rules as import_rules  # noqa: E402
import vale_wattle_rules as rules  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet
FBX_FLAG = "Interchange.FeatureFlags.Import.FBX"


def main_checkout():
    """The main checkout's root (a lane worktree's own Saved/ has no Court packs); this repo without git or a .git common dir."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def material(name=rules.MATERIAL, folder=rules.KIT_FOLDER, recompile=True):
    """Codex's Thorn material, rebuilt in place (meshes keep pointing at it). import_vale_alder.py builds its copy in its own folder
    with this graph and adds one term before compiling (recompile=False)."""
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", rules.NANITE)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    prop = unreal.MaterialProperty
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -320, 0)
    if not mel.connect_material_property(tint, "", prop.MP_BASE_COLOR):
        raise RuntimeError("Thorn: vertex colour")
    for i, (target, value) in enumerate(((prop.MP_ROUGHNESS, rules.ROUGHNESS), (prop.MP_METALLIC, rules.METALLIC))):
        node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 170 + i * 140)
        node.set_editor_property("r", value)
        if not mel.connect_material_property(node, "", target):
            raise RuntimeError("Thorn: constant")
    if not recompile:
        return mat
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise RuntimeError("Thorn: not saved")
    return mat


def import_one(fbx, row, mat):
    name = row["name"]
    record = import_rules.check_record(dict(row))
    mesh = api.import_mesh(str(fbx), rules.KIT_FOLDER, record, name, nanite=rules.NANITE, vertex_colours=True)
    if mesh.get_path_name() != f"{rules.KIT_FOLDER}/{name}.{name}":
        raise RuntimeError(f"{name}: imported as {mesh.get_path_name()}")
    triangles = mesh.get_static_mesh_description(0).get_triangle_count()
    if triangles != row["triangles"]:
        raise RuntimeError(f"{name}: {triangles} triangles, the release says {row['triangles']}")
    mesh.set_material(0, mat)
    ns = mesh.get_editor_property("nanite_settings")
    ns.shape_preservation = getattr(unreal.NaniteShapePreservation, rules.SHAPE_PRESERVATION)
    mesh.set_editor_property("nanite_settings", ns)
    mesh_tools.remove_collisions(mesh)
    eal.set_metadata_tag(mesh, "ContentionSourceSha256", row["sha256"])
    if not eal.save_loaded_asset(mesh, False):
        raise RuntimeError(f"{name}: not saved")
    out = api.describe(mesh)
    out["source_triangles"] = triangles
    out["sha256"] = row["sha256"]
    shape = mesh.get_editor_property("nanite_settings").shape_preservation
    out["shape_preservation"] = str(shape)
    if (out["materials"] != [mat.get_path_name()] or out["nanite"] != rules.NANITE
            or shape != getattr(unreal.NaniteShapePreservation, rules.SHAPE_PRESERVATION)):
        raise RuntimeError(f"{name}: material {out['materials']}, nanite {out['nanite']}, shape preservation {shape}")
    return out


def main():
    folder = Path(os.environ.get("CONTENTION_WATTLE") or main_checkout() / "Saved/Court/Wattle916Kit")
    court = Path(REPO) / "tools/art/court"
    jobs = rules.check_release(folder, json.loads((court / "wattle_release.json").read_bytes()),
                               json.loads((court / "wattle_cut.json").read_bytes()),
                               json.loads((court / "wattle_install.json").read_bytes()))   # before anything is written
    mat = material()
    # WATTLE.md: the legacy FBX importer (Interchange.FeatureFlags.Import.FBX=0), as Codex's own import; the project's setting is put
    # back afterwards, and only if this changed it (setup_eject.py does the same).
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    was = unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG)
    try:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 0")
            if unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG):
                raise RuntimeError(f"could not turn {FBX_FLAG} off for the hedge import")
        report = [import_one(fbx, row, mat) for fbx, row in jobs]
    finally:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 1")
    out = Path(REPO) / "Saved/vale_wattle_import.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    unreal.log(f"CONTENTION Vale Wattle: {len(report)} meshes in {rules.KIT_FOLDER} from {folder} -> {out}")


if __name__ == "__main__":
    main()
