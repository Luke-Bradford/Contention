"""The unlit flat-colour material of the id capture (#725), made by script (CLAUDE.md rule 5).

Run headless from the repo root:
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_scene_gate.py" -unattended

Creates /Game/Dev/SceneGate/M_IdFlat (Content/ is Perforce, never git): an opaque unlit material whose emissive colour is the vector
parameter "Id". `Contention.IdCapture` (Source/Contention/Private/ContentionIdCapture.cpp) puts a dynamic instance of it on every mesh
component of every registered object, with the object's id colour. Nothing else about the material matters: no lighting, no texture."""
import unreal

DIR = "/Game/Dev/SceneGate"
NAME = "M_IdFlat"

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary

if eal.does_asset_exist(f"{DIR}/{NAME}"):
    eal.delete_asset(f"{DIR}/{NAME}")
mat = assets.create_asset(NAME, DIR, unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
# Usable on every mesh type the registered objects are made of (static, instanced, skeletal, Nanite).
for flag in ("used_with_skeletal_mesh", "used_with_instanced_static_meshes", "used_with_nanite"):
    try:
        mat.set_editor_property(flag, True)
    except Exception as exc:  # a flag the engine version does not expose: the material still works on static meshes
        unreal.log_warning(f"CONTENTION scene gate: {flag} not set ({exc})")
param = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -300, 0)
param.set_editor_property("parameter_name", "Id")
param.set_editor_property("default_value", unreal.LinearColor(1.0, 0.0, 1.0, 1.0))
mel.connect_material_property(param, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
print("CONTENTION scene gate material ready:", f"{DIR}/{NAME}")
