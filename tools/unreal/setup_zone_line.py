"""Build M_ZoneLine, the material of the start-zone outlines (#1137), by script (CLAUDE.md rule 5).

The battle's map view (ContentionMapView.cpp BuildStartZones) draws each side's start zone as a thin ribbon of instanced cubes on the
drawn ground in the side's faction colour, for the opening only: full strength, then faded out on vfx.json start_zones' times, then
hidden (ContentionStartZones). One dynamic instance per side sets:
  Color    the faction colour (data/factions.json), lit as the grey box's BasicShapeMaterial "Color" was
  Opacity  1 (full strength) down to 0; the ground shows through even at 1 (PEAK)
#1309: translucent (lit per pixel, as a surface), so it writes no depth. It was masked with a dithered Opacity; lying on the ground,
the dithered pixels' depth darkened the ground between them, so late in the fade the mark read as a solid dark bar. It casts no
shadow (the view also turns shadows off on the ribbon). Rebuilt in place, so anything that holds the material keeps it.

Run headless (under the shared editor lock), from the worktree:
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -script="<worktree>/tools/unreal/setup_zone_line.py" -unattended
Creates /Game/Vfx/M_ZoneLine (Content/ lives in Perforce, never git). Touches no other asset.
"""
import unreal

ROOT = "/Game/Vfx"
NAME = "M_ZoneLine"
ROUGH = 0.6
PEAK = 0.65   # opacity at full strength: a mark on the ground, never a solid bar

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
        # In place: delete_asset is a force delete and would null anything that reads the material.
        mat = unreal.load_asset(path)
        if not isinstance(mat, unreal.Material):
            raise ValueError(f"{path} is not a Material")
        mel.delete_all_material_expressions(mat)
    else:
        mat = assets.create_asset(NAME, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    colour = node(mat, unreal.MaterialExpressionVectorParameter, -450, 0, parameter_name="Color",
                  default_value=unreal.LinearColor(1, 1, 1, 1))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionConstant, -450, 200, r=ROUGH)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    opacity = node(mat, unreal.MaterialExpressionScalarParameter, -700, 350, parameter_name="Opacity", default_value=1.0)
    peak = node(mat, unreal.MaterialExpressionMultiply, -450, 350, const_b=PEAK)
    link(opacity, "", peak, "A")
    mel.connect_material_property(peak, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, only_if_is_dirty=False)
    unreal.log(f"CONTENTION zone line: {path} built (translucent, Opacity x {PEAK}, ISM)")


if __name__ in ("__main__", "__builtin__"):
    build()
