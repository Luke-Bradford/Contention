"""Build M_RuinRubble (#713, docs/design/construction.md 7.3): the ruin kit's solid material with its textures and a tint as
parameters, so a heap of a building's rubble can be drawn in the colour of what it is made of (ContentionConstruction's looks; the
map view makes one instance per kit family and construction material).

The same graph as tools/unreal/setup_ruins.py's M_Ruin_<family>: base colour x vertex colour (the kit's baked shade) x Tint,
normal, ORM (R occlusion, G roughness, B metallic); used with instanced static meshes. Only this one asset is written: the kit's own
materials, meshes and Codex's burnt copies are not touched. Run again, it rebuilds the material in place (never deleted: an
instance made from it keeps its parent).

Run headless from the repo root (the shared editor lock first, CLAUDE.md):
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -script="<worktree>/tools/unreal/setup_construction_rubble.py"
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)

FOLDER = "/Game/Environment/Ruins/Rubble"
NAME = "M_RuinRubble"
TEXTURES = "/Game/Environment/Ruins/Textures"

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
SAMPLERS = unreal.MaterialSamplerType


def log(text):
    unreal.log(f"setup_construction_rubble: {text}")


def material():
    path = f"{FOLDER}/{NAME}"
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
        return mat
    return assets.create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())


def texture(name):
    tex = unreal.load_asset(f"{TEXTURES}/{name}")
    if tex is None:
        raise SystemExit(f"{TEXTURES}/{name} missing: run tools/unreal/setup_ruins.py first")
    return tex


def main():
    # Every input first: a missing texture stops the run before the material is touched.
    textures = {key: texture(f"T_Ruin_render_{key}") for key in ("basecolor", "normal", "orm")}
    mat = material()
    level_rig.setp(mat, used_with_instanced_static_meshes=True, used_with_nanite=True)
    y = 0

    def node(cls, x=-700, **props):
        nonlocal y
        e = mel.create_material_expression(mat, cls, x, y)
        y += 240
        level_rig.setp(e, **props)
        return e

    def link(a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise SystemExit(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    colour = node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="BaseColor",
                  texture=textures["basecolor"], sampler_type=SAMPLERS.SAMPLERTYPE_COLOR)
    normal = node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="Normal",
                  texture=textures["normal"], sampler_type=SAMPLERS.SAMPLERTYPE_NORMAL)
    orm = node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="ORM",
               texture=textures["orm"], sampler_type=SAMPLERS.SAMPLERTYPE_MASKS)
    vertex = node(unreal.MaterialExpressionVertexColor)
    tint = node(unreal.MaterialExpressionVectorParameter, parameter_name="Tint",
                default_value=unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    shaded = node(unreal.MaterialExpressionMultiply, x=-400)
    link(colour, "", shaded, "A")
    link(vertex, "", shaded, "B")
    tinted = node(unreal.MaterialExpressionMultiply, x=-200)
    link(shaded, "", tinted, "A")
    link(tint, "", tinted, "B")
    mel.connect_material_property(tinted, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    mat.modify(True)
    if not eal.save_loaded_asset(mat, False):
        raise SystemExit(f"{FOLDER}/{NAME} was not saved")
    log(f"built {FOLDER}/{NAME}: BaseColor, Normal, ORM, Tint")


if __name__ == "__main__":
    main()
