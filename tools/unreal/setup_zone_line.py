"""Build M_ZoneLine, the material of the start-zone outlines (#1137), by script (CLAUDE.md rule 5).

The battle's map view (ContentionMapView.cpp BuildStartZones) draws each side's start zone as a low kerb of instanced cubes in the
side's faction colour, for the opening only: full strength, then faded out on vfx.json start_zones' times, then hidden
(ContentionStartZones). One dynamic instance per side sets:
  Color    the faction colour (data/factions.json), lit as the grey box's BasicShapeMaterial "Color" was
  Opacity  1 (solid) down to 0, dithered (DitherTemporalAA, resolved by TSR into a see-through look)
Masked, not translucent: lit and sorted as the solid kerb it replaces, and it stops drawing once the view hides it.
In the shadow pass it is cut by the same dither, so its shadow fades with it.

Run headless (under the shared editor lock), from the worktree:
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -script="<worktree>/tools/unreal/setup_zone_line.py" -unattended
Creates /Game/Vfx/M_ZoneLine (Content/ lives in Perforce, never git). Touches no other asset.
"""
import unreal

ROOT = "/Game/Vfx"
NAME = "M_ZoneLine"
ROUGH = 0.6
DITHER = "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def build():
    path = f"{ROOT}/{NAME}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset(NAME, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    colour = node(mat, unreal.MaterialExpressionVectorParameter, -450, 0, parameter_name="Color",
                  default_value=unreal.LinearColor(1, 1, 1, 1))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionConstant, -450, 200, r=ROUGH)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    opacity = node(mat, unreal.MaterialExpressionScalarParameter, -700, 350, parameter_name="Opacity", default_value=1.0)
    dither = node(mat, unreal.MaterialExpressionMaterialFunctionCall, -450, 350)
    dither.set_material_function(unreal.load_asset(DITHER))
    link(opacity, "", dither, "Alpha Threshold")
    mel.connect_material_property(dither, "", unreal.MaterialProperty.MP_OPACITY_MASK)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log(f"CONTENTION zone line: {path} built (masked, dithered Opacity, ISM)")


build()
