"""Darken the wreck atlas material of the run-13 vehicles (#633): at 150 m the burnt-out wrecks of #634 read ash-white
beside the Blender sheet (D:/Contention/work/assets-r13-army/evidence/states), which has them rust-brown and soot-black.

Run headless from the repo root (seconds, no reimport):
  set CONTENTION_WRECK_VALUE=0.5      (optional: the multiplier on the base colour, 0.05 to 1; default wreck_look.WRECK_VALUE)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/tune_wreck_material.py"

Puts a Multiply by the scalar parameter WreckValue between the base-colour expression and the base-colour input of
M_Vehicle_wreck, or, when it is already there, only sets the parameter's value (run again with another number to change
it). setup_vehicles_r13.py builds the material again from scratch with the same multiplier (wreck_look.WRECK_VALUE).
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)
import wreck_look  # noqa: E402  (this folder: the value and its range, with tests)

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def find_material():
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    found = registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Material"))
    paths = [str(a.package_name) for a in found if str(a.asset_name) == "M_Vehicle_wreck"]
    if len(paths) != 1:
        raise SystemExit(f"expected one M_Vehicle_wreck, found {paths}: run tools/unreal/setup_vehicles_r13.py first")
    return unreal.load_asset(paths[0])


def main():
    value = wreck_look.parse_value(os.environ.get("CONTENTION_WRECK_VALUE"))
    mat = find_material()
    base = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    if base is None:
        raise SystemExit("M_Vehicle_wreck has no base colour expression")
    param = None
    if isinstance(base, unreal.MaterialExpressionMultiply):
        for e in mel.get_inputs_for_material_expression(mat, base):
            if isinstance(e, unreal.MaterialExpressionScalarParameter) and str(e.get_editor_property("parameter_name")) == wreck_look.PARAMETER:
                param = e
    if param is not None:
        level_rig.setp(param, default_value=value)
    else:
        param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, -420)
        level_rig.setp(param, parameter_name=wreck_look.PARAMETER, default_value=value)
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, -300)
        out = mel.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_BASE_COLOR)
        if not mel.connect_material_expressions(base, out, mul, "A"):
            raise SystemExit("cannot connect the base colour into the multiply")
        if not mel.connect_material_expressions(param, "", mul, "B"):
            raise SystemExit("cannot connect the parameter into the multiply")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)
    unreal.log(f"CONTENTION wreck material: {mat.get_path_name()} base colour x {value}")


main()
