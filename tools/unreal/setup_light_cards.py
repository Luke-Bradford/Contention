"""M_LightCard for Contention.LightCards (#748): a matte grey-card material, made by script (Content/ is not in git).

Run: UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_light_cards.py" -unattended
Base colour = the vector parameter "Color" (the command sets 0.18 or 0.80), roughness 1, specular 0, metallic 0, two-sided so the card reads from either
side. Nothing else: the card must reflect diffusely and only as much as its base colour says (a grey card's reflectance is its albedo)."""
import unreal

PATH = "/Game/TownEdge"
NAME = "M_LightCard"
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

eal.make_directory(PATH)
if eal.does_asset_exist(f"{PATH}/{NAME}"):
    eal.delete_asset(f"{PATH}/{NAME}")
mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("two_sided", True)
colour = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
colour.set_editor_property("parameter_name", "Color")
colour.set_editor_property("default_value", unreal.LinearColor(0.18, 0.18, 0.18, 1.0))
rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
rough.set_editor_property("r", 1.0)
spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 300)
spec.set_editor_property("r", 0.0)
metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 400)
metal.set_editor_property("r", 0.0)
mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
mel.recompile_material(mat)
eal.save_loaded_asset(mat)
print(f"CONTENTION light card material: {PATH}/{NAME}")
