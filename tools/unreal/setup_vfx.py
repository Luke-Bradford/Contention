"""Build the combat-effect assets (#223, docs/design/combat-vfx.md) by script (CLAUDE.md rule 5).
UContentionVfxComponent draws every effect as camera-facing quads in a few instanced static meshes, fed each frame
from the sim's events (no Niagara graphs: those are binary assets a script cannot build or review; the spec allows an
instanced manager, spike 04 section 3). Per-instance custom data carries colour, opacity and the atlas cell.

Run headless from the repo root:
  python tools/unreal/vfx_textures.py --out Saved/Vfx
  UnrealEditor-Cmd.exe <abs path>/Contention.uproject -run=pythonscript -script="<abs path>/tools/unreal/setup_vfx.py" -unattended

Creates, under /Game/Vfx (Content/ lives in Perforce, never git):
  Textures/T_Vfx*   the self-made sprites from Saved/Vfx (vfx_textures.py)
  M_VfxGlow         unlit additive sprite: emissive = sprite x custom data 0-2 (HDR colour, opacity folded in)
  MI_VfxFlash, MI_VfxGlow, MI_VfxStreak   its instances (muzzle star, round glow, tracer streak)
  M_VfxPuff         lit translucent smoke / dust / soil: base colour = custom data 0-2 x the sprite's baked light,
                    opacity = sprite alpha x custom data 3, atlas cell offset = custom data 4-5; soft where it meets
                    the ground (depth fade)
  M_VfxScorch       blast scorch decal; fades with the decal component's fade-out (DecalLifetimeOpacity)
The names are the C++ contract (ContentionVfxComponent.cpp).
"""
import os

import unreal

ROOT = "/Game/Vfx"
TEX_DIR = f"{ROOT}/Textures"
SRC = os.environ.get("CONTENTION_VFX_TEXTURES",
                     os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Vfx"))

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def import_texture(name, srgb):
    path = os.path.join(SRC, name + ".png")
    if not os.path.isfile(path):
        raise SystemExit(f"{path} missing: run tools/unreal/vfx_textures.py first")
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = TEX_DIR
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    tex = unreal.load_asset(f"{TEX_DIR}/{name}")
    if tex is None:
        raise RuntimeError(f"import failed: {path}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    # Small and needed the instant an effect starts: a streamed texture's first frames use a fallback mip, which
    # showed a blast's scorch decal as a grey square.
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    eal.save_loaded_asset(tex)
    return tex


def fresh(name, cls=unreal.Material, factory=None):
    path = f"{ROOT}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, ROOT, cls, factory or unreal.MaterialFactoryNew())


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def mul(mat, x, y, a, b, a_out="", b_out=""):
    e = node(mat, unreal.MaterialExpressionMultiply, x, y)
    link(a, a_out, e, "A")
    link(b, b_out, e, "B")
    return e


def custom(mat, x, y, index):
    return node(mat, unreal.MaterialExpressionPerInstanceCustomData, x, y, data_index=index)


def custom3(mat, x, y, index):
    return node(mat, unreal.MaterialExpressionPerInstanceCustomData3Vector, x, y, data_index=index)


def build_glow(default_sprite):
    mat = fresh("M_VfxGlow")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    sprite = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 0, parameter_name="Sprite",
                  texture=default_sprite)
    colour = custom3(mat, -600, 300, 0)
    lit = mul(mat, -300, 100, sprite, colour, "R")
    # Exposure-invariant: x 1 / eye adaptation, so a custom-data colour of 1 shows as white on screen however the scene
    # is lit (the battle map's sun is 1 lux with auto exposure; a physical value would be wrong as soon as lighting
    # changes). The C++ side's glow constants are therefore screen brightness, not nits.
    inverse = node(mat, unreal.MaterialExpressionEyeAdaptationInverse, -300, 300)
    emissive = mul(mat, -100, 150, lit, inverse)
    mel.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def glow_instance(name, parent, sprite):
    mi = fresh(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    mel.set_material_instance_texture_parameter_value(mi, "Sprite", sprite)
    eal.save_loaded_asset(mi)


def build_puff(sprite):
    mat = fresh("M_VfxPuff")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode",
                            unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    # Atlas: the quad's UV x 0.5 plus the cell offset (custom data 4, 5).
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 0, u_tiling=0.5, v_tiling=0.5)
    offset = node(mat, unreal.MaterialExpressionAppendVector, -1100, 150)
    link(custom(mat, -1300, 150, 4), "", offset, "A")
    link(custom(mat, -1300, 250, 5), "", offset, "B")
    cell_uv = node(mat, unreal.MaterialExpressionAdd, -900, 50)
    link(uv, "", cell_uv, "A")
    link(offset, "", cell_uv, "B")
    tex = node(mat, unreal.MaterialExpressionTextureSample, -700, 0, texture=sprite)
    link(cell_uv, "", tex, "UVs")
    colour = custom3(mat, -700, 300, 0)
    base = mul(mat, -400, 100, tex, colour, "R")
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(node(mat, unreal.MaterialExpressionConstant, -400, 250, r=1.0), "",
                                  unreal.MaterialProperty.MP_ROUGHNESS)
    alpha = mul(mat, -400, 400, tex, custom(mat, -700, 450, 3), "A")
    soft = node(mat, unreal.MaterialExpressionDepthFade, -200, 400, fade_distance_default=120.0)
    link(alpha, "", soft, "Opacity")
    mel.connect_material_property(soft, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def build_scorch(sprite):
    mat = fresh("M_VfxScorch")
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    tex = node(mat, unreal.MaterialExpressionTextureSample, -600, 0, texture=sprite)
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(node(mat, unreal.MaterialExpressionConstant, -300, 200, r=0.95), "",
                                  unreal.MaterialProperty.MP_ROUGHNESS)
    life = node(mat, unreal.MaterialExpressionDecalLifetimeOpacity, -600, 300)
    mel.connect_material_property(mul(mat, -300, 300, tex, life, "A"), "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


textures = {name: import_texture(name, srgb) for name, srgb in (
    ("T_VfxPuff", False), ("T_VfxFlash", False), ("T_VfxGlow", False), ("T_VfxStreak", False), ("T_VfxScorch", True))}
glow = build_glow(textures["T_VfxGlow"])
glow_instance("MI_VfxFlash", glow, textures["T_VfxFlash"])
glow_instance("MI_VfxGlow", glow, textures["T_VfxGlow"])
glow_instance("MI_VfxStreak", glow, textures["T_VfxStreak"])
build_puff(textures["T_VfxPuff"])
build_scorch(textures["T_VfxScorch"])
eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
print("CONTENTION vfx assets ready:", ROOT)
