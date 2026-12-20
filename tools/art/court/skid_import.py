"""Create the plate landing material once in an isolated Unreal stage."""

from pathlib import Path

import unreal as ue

from brew import private_stage

DEST = "/Game/Bench/Court/Skid"
NAME = "M_PlateScuff"


def run(root):
    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(root, stage)
    if ((stage / "Content/Bench/Court/Skid").exists()
            or ue.EditorAssetLibrary.does_directory_exist(DEST)):
        raise FileExistsError("Use a fresh Skid destination")
    tools = ue.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(NAME, DEST, ue.Material, ue.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Could not create mark material")
    lib = ue.MaterialEditingLibrary
    # Opaque geometry. Colour and roughness are linear vertex data.
    tint = lib.create_material_expression(mat, ue.MaterialExpressionVertexColor, -520, 0)
    glint = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -286, 200)
    glint.set_editor_property("r", .19)
    for node, port, prop in ((tint, "", ue.MaterialProperty.MP_BASE_COLOR),
                             (tint, "A", ue.MaterialProperty.MP_ROUGHNESS),
                             (glint, "", ue.MaterialProperty.MP_SPECULAR)):
        if not lib.connect_material_property(node, port, prop):
            raise RuntimeError("Cannot bind " + str(prop))
    lib.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(NAME)
