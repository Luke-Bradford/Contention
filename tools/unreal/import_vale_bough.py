"""Import Codex's Bough916Kit (#1169, tools/art/court/BOUGH.md) for Brodek Vale's field margins and fallen crowns (#1176).

Run headless under the editor lock, from the worktree:
  set CONTENTION_BOUGH=<folder>   (Codex's private delivery; default: Saved/Court/Bough916Kit in the main checkout, found through
                                   git's common dir so a lane worktree reads the same delivery)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/import_vale_bough.py"

Writes (Content/ lives in Perforce, never git), in place, so a re-run replaces the same assets:
  /Game/Environment/Vale/Bough/M_ValeBough       Codex's plant material (bough_import.py): vertex colour, roughness .72, metallic 0,
                                                 opaque, one-sided; flagged for Nanite and instanced meshes
  /Game/Environment/Vale/Bough/M_ValeBoughFade   the same for the grass clumps, masked and dithered out by PerInstanceFadeAmount
                                                 (the HISM cull distances), as the dressing's own grass fades
  /Game/Environment/Vale/Bough/SM_<name>         the 24 meshes, checked against their records (size, pivot, slot, triangles), no
                                                 collision, Nanite on except the grass
and Saved/vale_bough_import.json (what each imported mesh is). Nothing else is touched: the dressing set under
/Game/Environment/Dressing/Meshes keeps its own meshes (every other map draws them), and Codex's bough_import.py, which wants a
private stage project, is not run here. The delivery is checked against tools/art/court/bough_release.json before anything is written.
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
import vale_bough_rules as rules  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet
DITHER = "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"


def main_checkout():
    """The main checkout's root (a lane worktree's own Saved/ has no Court packs); this repo without git or a .git common dir."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def material(name, fade, folder=rules.KIT_FOLDER, recompile=True):
    """Codex's plant material, rebuilt in place (meshes keep pointing at it). import_vale_alder.py builds its copies in its own folder
    with this graph and adds one term before compiling (recompile=False)."""
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", not fade)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if fade else unreal.BlendMode.BLEND_OPAQUE)
    prop = unreal.MaterialProperty
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -320, 0)
    if not mel.connect_material_property(tint, "", prop.MP_BASE_COLOR):
        raise RuntimeError(f"{name}: vertex colour")
    for i, (target, value) in enumerate(((prop.MP_ROUGHNESS, rules.ROUGHNESS), (prop.MP_METALLIC, rules.METALLIC))):
        node = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 170 + i * 140)
        node.set_editor_property("r", value)
        if not mel.connect_material_property(node, "", target):
            raise RuntimeError(f"{name}: constant")
    if fade:
        amount = mel.create_material_expression(mat, unreal.MaterialExpressionPerInstanceFadeAmount, -900, 500)
        dither = mel.create_material_expression(mat, unreal.MaterialExpressionMaterialFunctionCall, -600, 500)
        dither.set_material_function(unreal.load_asset(DITHER))
        # 1 while the clump is fully shown, 0 at the far cull distance (setup_dressing.py build_cover, checked in game)
        if not mel.connect_material_expressions(amount, "", dither, "Alpha Threshold"):
            raise RuntimeError(f"{name}: fade")
        if not mel.connect_material_property(dither, "", prop.MP_OPACITY_MASK):
            raise RuntimeError(f"{name}: opacity mask")
    if not recompile:
        return mat
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise RuntimeError(f"{name}: not saved")
    return mat


def import_one(fbx, row, mats):
    name = row["name"]
    record = import_rules.check_record(dict(row))
    mesh = api.import_mesh(str(fbx), rules.KIT_FOLDER, record, name, nanite=rules.nanite_for(name), vertex_colours=True)
    if mesh.get_path_name() != f"{rules.KIT_FOLDER}/{name}.{name}":
        raise RuntimeError(f"{name}: imported as {mesh.get_path_name()}")
    triangles = mesh.get_static_mesh_description(0).get_triangle_count()
    if triangles != row["triangles"]:
        raise RuntimeError(f"{name}: {triangles} triangles, the release says {row['triangles']}")
    mesh.set_material(0, mats[rules.material_for(name)])
    mesh_tools.remove_collisions(mesh)
    eal.set_metadata_tag(mesh, "ContentionSourceSha256", row["sha256"])
    if not eal.save_loaded_asset(mesh, False):
        raise RuntimeError(f"{name}: not saved")
    out = api.describe(mesh)
    out["source_triangles"] = triangles
    out["sha256"] = row["sha256"]
    return out


def main():
    folder = Path(os.environ.get("CONTENTION_BOUGH") or main_checkout() / "Saved/Court/Bough916Kit")
    release = json.loads((Path(REPO) / "tools/art/court/bough_release.json").read_bytes())
    jobs = rules.check_release(folder, release)       # before anything is written
    mats = {rules.MATERIAL: material(rules.MATERIAL, False), rules.FADE_MATERIAL: material(rules.FADE_MATERIAL, True)}
    report = [import_one(fbx, row, mats) for fbx, row in jobs]
    out = Path(REPO) / "Saved/vale_bough_import.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    unreal.log(f"CONTENTION Vale Bough: {len(report)} meshes in {rules.KIT_FOLDER} from {folder} -> {out}")


if __name__ == "__main__":
    main()
