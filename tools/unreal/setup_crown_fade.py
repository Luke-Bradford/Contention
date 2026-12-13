"""Build M_CrownFade, the see-through material of the crown fade (#309, docs/design/map01-dressing.md 2.7), by script
(CLAUDE.md rule 5).

The battle's map view (ContentionMapViewCrowns.cpp) swaps a tree whose crown hides a unit the player sees for an
instance of the same mesh with this material on every slot. Per instance custom data (ContentionCrownFade.h):
  0  world z (cm) where the crown starts: below it the copy is solid, so the trunk stays where it was
  1  the crown's opacity, 1 (solid) down to FadedOpacity, eased in and out by the view
The crown is dithered (DitherTemporalAA, resolved by TSR into a see-through look); in the shadow pass it stays solid, so
the tree's shadow on the ground does not change while the camera looks through it. Masked, two-sided, flat dark colour:
the copy is a reading aid, not the tree's look (the look of the copy is visual work, left to the art lane).

Run headless (under the shared editor lock), from the worktree:
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -script="<worktree>/tools/unreal/setup_crown_fade.py" -unattended
Creates /Game/Environment/Dressing/M_CrownFade (Content/ lives in Perforce, never git). Touches no other asset.
"""
import unreal

ROOT = "/Game/Environment/Dressing"
NAME = "M_CrownFade"
# Flat colour of the copy: the dressing bark's mid tone (setup_dressing.py PLANTS["bark"]), lit as usual.
COLOUR = (0.08, 0.07, 0.06)
ROUGH = 0.9
SPEC = 0.25
# The crown starts over this many cm above custom data 0 (a soft edge, not a line across the trunk).
BLEND_CM = 50.0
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
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    # In the crown: 0 at custom data 0 (the crown's base), 1 a BLEND_CM higher.
    wpos = node(mat, unreal.MaterialExpressionWorldPosition, -1400, 0)
    z = node(mat, unreal.MaterialExpressionComponentMask, -1250, 0, r=False, g=False, b=True, a=False)
    link(wpos, "", z, "")
    base = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1400, 150, data_index=0, const_default_value=-1.0e7)
    above = node(mat, unreal.MaterialExpressionSubtract, -1100, 0)
    link(z, "", above, "A")
    link(base, "", above, "B")
    ramp = node(mat, unreal.MaterialExpressionMultiply, -950, 0, const_b=1.0 / BLEND_CM)
    link(above, "", ramp, "A")
    in_crown = node(mat, unreal.MaterialExpressionSaturate, -800, 0)
    link(ramp, "", in_crown, "")
    # Opacity: solid below the crown, custom data 1 in it.
    opacity = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1400, 300, data_index=1, const_default_value=1.0)
    alpha = node(mat, unreal.MaterialExpressionLinearInterpolate, -650, 0, const_a=1.0)
    link(opacity, "", alpha, "B")
    link(in_crown, "", alpha, "Alpha")
    dither = node(mat, unreal.MaterialExpressionMaterialFunctionCall, -450, 0)
    dither.set_material_function(unreal.load_asset(DITHER))
    link(alpha, "", dither, "Alpha Threshold")
    # The shadow pass keeps the whole tree: its shadow does not flicker as the crown fades.
    solid = node(mat, unreal.MaterialExpressionConstant, -450, 200, r=1.0)
    shadow = node(mat, unreal.MaterialExpressionShadowReplace, -200, 0)
    link(dither, "", shadow, "Default")
    link(solid, "", shadow, "Shadow")
    mel.connect_material_property(shadow, "", unreal.MaterialProperty.MP_OPACITY_MASK)

    col = node(mat, unreal.MaterialExpressionConstant3Vector, -450, 400, constant=unreal.LinearColor(*COLOUR, 1))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionConstant, -450, 550, r=ROUGH)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = node(mat, unreal.MaterialExpressionConstant, -450, 650, r=SPEC)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    unreal.log(f"CONTENTION crown fade: {path} built (masked, two-sided, ISM + Nanite)")


build()
