"""Import Codex's Alder916Kit (#916 / PR #1242, tools/art/court/ALDER.md) for a Brodek Vale foliage-light trial (#1251).

Run headless under the editor lock, from the worktree, after import_vale_bough.py and import_vale_wattle.py:
  set CONTENTION_ALDER=<folder>   (Codex's private delivery, the kit root with Art/ and Install/; default: Saved/Court/Alder916Kit in
                                   the main checkout, found through git's common dir so a lane worktree reads the same delivery)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/import_vale_alder.py"

Writes (Content/ lives in Perforce, never git), in place, so a re-run replaces the same assets:
  /Game/Environment/Vale/Alder/M_AlderBough       the game's M_ValeBough graph (import_vale_bough.material: vertex colour, roughness
  /Game/Environment/Vale/Alder/M_AlderBoughFade   .72, metallic 0, one-sided, the grass's dithered fade) and M_ValeThorn's
  /Game/Environment/Vale/Alder/M_AlderThorn       (import_vale_wattle.material), each plus Codex's one change (alder_import.light):
                                                  the two-sided foliage shading model and subsurface colour = vertex RGB x vertex
                                                  alpha x 0.82 / 0.92 / 0.63 (vale_alder_rules.MATERIALS)
  /Game/Environment/Vale/Alder/SM_<name>          the 20 meshes the game draws (vale_alder_rules.DRAWN), checked against their
                                                  records (size, pivot, slot, triangles), with the vertex colours (and so the leaf
                                                  alpha), no collision, and the Nanite settings of the Bough or Wattle mesh of the
                                                  same name (on with that mesh's shape preservation, off for the grass), through the
                                                  legacy FBX importer as Codex's (vale_hauler_import.import_part)
and Saved/vale_alder_import.json (what each imported mesh is). Nothing else is touched: Bough's and Wattle's meshes and materials stay
as they are (the map view switches between the two sets, Contention.ValeAlder), Codex's Install/ uassets (package paths under his
/Game/Bench) are only hash-checked (alder_install.json), and Reed's 12 verge pieces are checked but not imported (the game has no Reed
binding). The whole delivery is checked against tools/art/court/alder_release.json before anything is written. The leaf masks are
checked after import by the Contention.ValeAlder.Masks automation test.
"""
import json
import os
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import asset_import as api  # noqa: E402
import asset_import_rules as import_rules  # noqa: E402
import import_vale_bough as bough  # noqa: E402
import import_vale_wattle as wattle  # noqa: E402
import vale_alder_rules as rules  # noqa: E402

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet
FBX_FLAG = "Interchange.FeatureFlags.Import.FBX"


def light(mat, amount):
    """Codex's alder_import.light, unchanged in effect (test_vale_alder.py pins its text): the foliage shading model, and the
    vertex colour times its alpha times `amount` into the subsurface colour. Sidedness, roughness and the fade graph are left as
    built."""
    tint = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(tint, unreal.MaterialExpressionVertexColor):
        raise ValueError(f"{mat.get_name()}: expected plant vertex paint on base colour")
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    scale = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -520, 480)
    scale.set_editor_property("const_b", amount)
    transmit = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -240, 480)
    for src, output, dest, pin in ((tint, "A", scale, "A"), (scale, "", transmit, "B"), (tint, "", transmit, "A")):
        if not mel.connect_material_expressions(src, output, dest, pin):
            raise RuntimeError(f"{mat.get_name()}: leaf mask connection")
    if not mel.connect_material_property(transmit, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR):
        raise RuntimeError(f"{mat.get_name()}: foliage transmission")
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise RuntimeError(f"{mat.get_name()}: not saved")
    return mat


def materials():
    out = {}
    for name, (source, amount) in rules.MATERIALS.items():
        if source == wattle.rules.MATERIAL:
            mat = wattle.material(name, rules.KIT_FOLDER, recompile=False)
        else:
            mat = bough.material(name, source == bough.rules.FADE_MATERIAL, rules.KIT_FOLDER, recompile=False)
        out[name] = light(mat, amount)
    return out


def import_one(fbx, row, mats):
    name = row["name"]
    record = import_rules.check_record(dict(row))
    origin = unreal.load_asset(rules.origin_path(name))
    if not isinstance(origin, unreal.StaticMesh):
        raise RuntimeError(f"{name}: {rules.origin_path(name)} missing (run import_vale_bough.py and import_vale_wattle.py first)")
    keep = origin.get_editor_property("nanite_settings")
    mesh = api.import_mesh(str(fbx), rules.KIT_FOLDER, record, name, nanite=keep.enabled, vertex_colours=True)
    if mesh.get_path_name() != f"{rules.KIT_FOLDER}/{name}.{name}":
        raise RuntimeError(f"{name}: imported as {mesh.get_path_name()}")
    triangles = mesh.get_static_mesh_description(0).get_triangle_count()
    if triangles != row["triangles"]:
        raise RuntimeError(f"{name}: {triangles} triangles, the release says {row['triangles']}")
    mat = mats[rules.material_for(name)]
    mesh.set_material(0, mat)
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = keep.enabled
    ns.shape_preservation = keep.shape_preservation
    mesh.set_editor_property("nanite_settings", ns)
    mesh_tools.remove_collisions(mesh)
    eal.set_metadata_tag(mesh, "ContentionSourceSha256", row["sha256"])
    if not eal.save_loaded_asset(mesh, False):
        raise RuntimeError(f"{name}: not saved")
    out = api.describe(mesh)
    out["source_triangles"] = triangles
    out["leaf_triangles"] = row["leaf_triangles"]
    out["sha256"] = row["sha256"]
    got = mesh.get_editor_property("nanite_settings")
    out["shape_preservation"] = str(got.shape_preservation)
    out["origin"] = rules.origin_path(name)
    if (out["materials"] != [mat.get_path_name()] or got.enabled != keep.enabled
            or got.shape_preservation != keep.shape_preservation):
        raise RuntimeError(f"{name}: material {out['materials']}, nanite {got.enabled}/{got.shape_preservation}, "
                           f"its namesake {keep.enabled}/{keep.shape_preservation}")
    return out


def main():
    folder = Path(os.environ.get("CONTENTION_ALDER") or wattle.main_checkout() / "Saved/Court/Alder916Kit")
    court = Path(REPO) / "tools/art/court"
    jobs = rules.check_release(folder, json.loads((court / "alder_release.json").read_bytes()),
                               json.loads((court / "alder_install.json").read_bytes()))   # before anything is written
    mats = materials()
    # The legacy FBX importer (Interchange.FeatureFlags.Import.FBX=0), as Codex's own import and Wattle's; the project's setting is
    # put back afterwards, and only if this changed it.
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    was = unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG)
    try:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 0")
            if unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG):
                raise RuntimeError(f"could not turn {FBX_FLAG} off for the Alder import")
        report = [import_one(fbx, row, mats) for fbx, row in jobs]
    finally:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 1")
    out = Path(REPO) / "Saved/vale_alder_import.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    unreal.log(f"CONTENTION Vale Alder: {len(report)} meshes and {len(mats)} materials in {rules.KIT_FOLDER} from {folder} -> {out}")


if __name__ == "__main__":
    main()
