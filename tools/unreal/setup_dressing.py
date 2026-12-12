"""Build the map-dressing assets (#222) by script (CLAUDE.md rule 5): materials for buildings, walls and plants, and the
meshes made by tools/unreal/dressing_meshes.py. AContentionMapView places them at run time from the sim's grid and
data/maps/<map>/dressing.json (ContentionDressing.h); nothing is placed in the level by hand.

Run headless from the repo root, after the Blender step:
  D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe -b -P tools/unreal/dressing_meshes.py -- --out Saved/Dressing
  set CONTENTION_CC0=D:/Contention/tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="tools/unreal/setup_dressing.py" -unattended

Creates, under /Game/Environment/Dressing (Content/ lives in Perforce, never git):
  Textures/   CC0 ambientCG sets (brick, plaster, stone, roof tiles, boards, concrete, metal, leaves)
  M_Surface   master material: one CC0 set, tiled in metres along the mesh UVs (the building and wall meshes the
              game builds carry metric UVs), tinted, darkened by vertex colour red (grime at plinths, eaves shadow)
  MI_*        one instance per surface in SURFACES below (the C++ side loads them by these names)
  M_Plant_*   bark, needles, dry leaves, hedge: world-position-mapped, so Blender UVs do not matter
  M_Prop_*    the same kind for the map props' paint, rust, glass, tin, boards, concrete, bale wrap (#307, PROPS below)
  Meshes/SM_* the FBX meshes from Saved/Dressing (Nanite on, no collision; plants and hedges never block anything in
              the game: the sim decides cover and sight, CLAUDE.md rule 3)
"""
import glob
import os

import unreal

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
ROOT = "/Game/Environment/Dressing"
TEX_DIR = f"{ROOT}/Textures"
MESH_DIR = f"{ROOT}/Meshes"
MESH_SRC = os.environ.get("CONTENTION_DRESSING_MESHES",
                          os.path.join(os.path.dirname(__file__), "..", "..", "Saved", "Dressing"))

# Surfaces for buildings and walls: ambientCG set, metres per texture repeat, tint (multiplies the CC0 colour),
# lowest roughness. Names are the C++ contract (ContentionDressing.h, SurfaceName). Wall tints (Plaster, PlasterOld,
# Whitewash, Concrete, Frame) were lowered in #665: sunlit walls were reaching sRGB 237 in the low-sun view (wanted under 225).
SURFACES = {
    "Plaster":      {"set": "Plaster007", "tile": 3.0, "tint": (0.74, 0.74, 0.73), "rough": 0.8},
    "PlasterOld":   {"set": "PaintedPlaster017", "tile": 3.0, "tint": (0.74, 0.74, 0.73), "rough": 0.8},
    "Whitewash":    {"set": "Plaster001", "tile": 3.0, "tint": (0.46, 0.46, 0.45), "rough": 0.85},
    "Brick":        {"set": "Bricks105", "tile": 2.0, "tint": (0.85, 0.85, 0.85), "rough": 0.8},
    "BrickRed":     {"set": "Bricks106A", "tile": 1.6, "tint": (0.8, 0.8, 0.8), "rough": 0.8},
    "Fieldstone":   {"set": "Rock063", "tile": 2.5, "tint": (0.85, 0.83, 0.8), "rough": 0.8},
    "RoofTiles":    {"set": "RoofingTiles012A", "tile": 2.5, "tint": (0.75, 0.62, 0.55), "rough": 0.6},
    "RoofSheet":    {"set": "MetalPlates013", "tile": 2.0, "tint": (0.40, 0.41, 0.40), "rough": 0.7},
    "RoofRust":     {"set": "Metal064", "tile": 3.0, "tint": (0.55, 0.42, 0.35), "rough": 0.7},
    "ChurchRoof":   {"set": "Metal027", "tile": 3.0, "tint": (0.30, 0.38, 0.34), "rough": 0.5},
    "Boards":       {"set": "Wood098", "tile": 2.0, "tint": (0.28, 0.25, 0.22), "rough": 0.8},
    "Door":         {"set": "Wood099", "tile": 1.5, "tint": (0.55, 0.42, 0.32), "rough": 0.7},
    "Concrete":     {"set": "Concrete046", "tile": 3.0, "tint": (0.70, 0.70, 0.68), "rough": 0.8},
    "Frame":        {"set": "Plaster002", "tile": 1.0, "tint": (0.85, 0.85, 0.83), "rough": 0.5},
    "Glass":        {"set": None, "colour": (0.012, 0.014, 0.016), "rough": 0.08},
    "Opening":      {"set": None, "colour": (0.006, 0.006, 0.006), "rough": 1.0},
    "Stone":        {"set": "Rock064", "tile": 1.5, "tint": (0.7, 0.7, 0.68), "rough": 0.7},
}

# Plant materials: base colour from two noise scales of a CC0 mask, world-mapped. Slot names from dressing_meshes.py.
PLANTS = {
    "bark":       {"dark": (0.05, 0.045, 0.04), "light": (0.16, 0.145, 0.125), "scale_m": 0.7, "rough": 0.85},
    # Birch (#293: one read as a plain white tree): chalky bark with black lenticel marks on the trunk and big limbs, and
    # dark purple-brown twigs in the crown, by height up the tree (mesh-local, so scale does not move it).
    "bark_birch": {"dark": (0.035, 0.032, 0.03), "light": (0.42, 0.41, 0.38), "scale_m": 0.35, "rough": 0.7,
                   "marks": 0.6, "crown": {"from_cm": 380.0, "to_cm": 700.0, "colour": (0.07, 0.05, 0.045)}},
    "bark_pine":  {"dark": (0.12, 0.05, 0.025), "light": (0.35, 0.15, 0.06), "scale_m": 0.6, "rough": 0.8},
    "needles":    {"dark": (0.006, 0.011, 0.005), "light": (0.022, 0.032, 0.013), "scale_m": 1.3, "rough": 0.75},
    "leaves_dry": {"dark": (0.035, 0.018, 0.008), "light": (0.10, 0.055, 0.025), "scale_m": 0.8, "rough": 0.8},
    # Hedges (#697): the hawthorn mass was one dark green; lifted a little, with a copper beech/hornbeam stretch (dead leaves
    # held into winter) and a dark evergreen (holly) one, picked along the run by the game (hedge_4..5, hedge_6).
    "hedge":      {"dark": (0.014, 0.021, 0.008), "light": (0.060, 0.068, 0.027), "scale_m": 0.9, "rough": 0.85,
                   "texture": "ScatteredLeaves009"},
    "hedge_dry":  {"dark": (0.026, 0.016, 0.008), "light": (0.080, 0.048, 0.022), "scale_m": 0.8, "rough": 0.85,
                   "texture": "ScatteredLeaves009"},
    "hedge_holly": {"dark": (0.004, 0.011, 0.006), "light": (0.020, 0.040, 0.020), "scale_m": 0.7, "rough": 0.6,
                    "texture": "ScatteredLeaves009"},
    "stone":      {"dark": (0.18, 0.18, 0.17), "light": (0.38, 0.38, 0.36), "scale_m": 0.5, "rough": 0.75},
    "soil":       {"dark": (0.035, 0.028, 0.02), "light": (0.11, 0.085, 0.065), "scale_m": 0.3, "rough": 0.7},
}

# Map prop materials (#307), built like the plant ones (M_Prop_<slot>): world-mapped two-colour variation, so the
# self-made prop meshes need no UVs. Linear colours; paint is faded and dirty (late autumn, wet: dressing.json mood).
PROPS = {
    "paint_red":     {"dark": (0.09, 0.012, 0.010), "light": (0.17, 0.028, 0.020), "scale_m": 1.5, "rough": 0.45},
    "paint_blue":    {"dark": (0.018, 0.030, 0.050), "light": (0.035, 0.055, 0.085), "scale_m": 1.5, "rough": 0.45},
    "paint_tractor": {"dark": (0.09, 0.016, 0.006), "light": (0.17, 0.035, 0.014), "scale_m": 0.8, "rough": 0.6},
    "paint_green":   {"dark": (0.025, 0.045, 0.028), "light": (0.055, 0.085, 0.050), "scale_m": 0.8, "rough": 0.7},
    "rust":          {"dark": (0.05, 0.020, 0.010), "light": (0.17, 0.065, 0.030), "scale_m": 0.4, "rough": 0.85},
    "char":          {"dark": (0.012, 0.011, 0.010), "light": (0.045, 0.040, 0.036), "scale_m": 0.4, "rough": 0.9},
    "rubber":        {"dark": (0.010, 0.010, 0.010), "light": (0.028, 0.027, 0.026), "scale_m": 0.5, "rough": 0.8},
    "glass":         {"dark": (0.008, 0.009, 0.011), "light": (0.025, 0.028, 0.032), "scale_m": 2.0, "rough": 0.1},
    "tin":           {"dark": (0.12, 0.12, 0.115), "light": (0.26, 0.255, 0.245), "scale_m": 0.6, "rough": 0.55},
    "boards":        {"dark": (0.025, 0.017, 0.011), "light": (0.075, 0.052, 0.033), "scale_m": 0.3, "rough": 0.85},
    "fence_wood":    {"dark": (0.075, 0.066, 0.052), "light": (0.17, 0.15, 0.12), "scale_m": 0.4, "rough": 0.85},
    "firewood":      {"dark": (0.06, 0.035, 0.017), "light": (0.20, 0.12, 0.055), "scale_m": 0.25, "rough": 0.85},
    "bale_wrap":     {"dark": (0.20, 0.215, 0.19), "light": (0.34, 0.36, 0.32), "scale_m": 0.5, "rough": 0.4},
    "manure":        {"dark": (0.025, 0.018, 0.012), "light": (0.07, 0.05, 0.03), "scale_m": 0.4, "rough": 0.6},
    "concrete":      {"dark": (0.07, 0.07, 0.066), "light": (0.15, 0.15, 0.14), "scale_m": 0.6, "rough": 0.85},
}

# Ground cover (#293): thin two-sided blades, coloured from root to tip by mesh-local height, varied per instance, lit
# as if they were the ground they stand on (world-up normal), and dithered out as the camera pulls away (the HISM cull
# distances the map view sets drive PerInstanceFadeAmount, 1 = shown). Masked, not Nanite.
COVER = {
    "grass":   {"root": (0.055, 0.060, 0.028), "tip": (0.30, 0.28, 0.14), "height_cm": 45.0},
    "weeds":   {"root": (0.060, 0.048, 0.030), "tip": (0.32, 0.25, 0.15), "height_cm": 80.0},
    "bracken": {"root": (0.070, 0.032, 0.014), "tip": (0.21, 0.085, 0.032), "height_cm": 60.0},
    "reed":    {"root": (0.070, 0.062, 0.036), "tip": (0.36, 0.30, 0.17), "height_cm": 110.0},
}
# Meshes drawn as ground cover: no Nanite (HISM distance fade), cast no shadows (set by the game).
# Poly Haven props arrive with no material (the FBX carries none): their slots are bound by name to the map-prop materials
# (#697: a bin, a barrel and a utility box drew as black blocks, the "black specks" in the yards).
PH_SLOTS = {
    "metal_trash_can": "tin", "metal_trash_can_rust": "rust", "metal_trash_can_rust_001": "rust",
    "Barrel_01": "paint_blue", "utility_box_01": "paint_green", "old_tyre": "rubber",
    "modular_electricity_poles_pieces": "boards", "modular_electricity_poles": "boards", "street_lamp_01": "tin",
}
assert all(v in PROPS for v in PH_SLOTS.values()), "PH_SLOTS names a material PROPS lacks"

COVER_MESHES = ("grass_", "tussock_", "weeds_", "bracken_", "reeds_", "log_", "stump_", "molehill_", "rock_")

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS


def import_file(path, dest_dir, dest_name):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = dest_dir
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    asset = unreal.load_asset(f"{dest_dir}/{dest_name}")
    if asset is None:
        raise RuntimeError(f"import failed: {path}")
    return asset


_TEX = {}


def texture_set(aid):
    if aid not in _TEX:
        base = f"{CC0}/{aid}/{aid}_2K-JPG_"
        out = {}
        for key, suffix, kind in (("color", "Color", "color"), ("normal", "NormalDX", "normal"),
                                  ("rough", "Roughness", "mask")):
            tex = import_file(base + suffix + ".jpg", TEX_DIR, f"T_{aid}_{suffix}")
            if kind == "normal":
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property("srgb", False)
            elif kind == "mask":
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
                tex.set_editor_property("srgb", False)
            eal.save_loaded_asset(tex)
            out[key] = tex
        _TEX[aid] = out
    return _TEX[aid]


def fresh_material(name, folder=ROOT):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def build_surface_master():
    """M_Surface: textures as parameters, UV0 (metres) / TileM, colour x Tint x vertex red (grime)."""
    mat = fresh_material("M_Surface")
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    tile = node(mat, unreal.MaterialExpressionScalarParameter, -1400, 150, parameter_name="TileM", default_value=2.0)
    uvs = node(mat, unreal.MaterialExpressionDivide, -1200, 0)
    link(uv, "", uvs, "A")
    link(tile, "", uvs, "B")
    samples = {}
    # A texture parameter needs a default texture of its sampler type, or the material fails to compile (checkerboard).
    defaults = texture_set("Plaster007")
    for i, (key, st, tex) in enumerate((("Color", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, defaults["color"]),
                                        ("Normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, defaults["normal"]),
                                        ("Rough", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, defaults["rough"]))):
        s = node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -900, i * 300, parameter_name=key,
                 sampler_type=st, sampler_source=WRAP, texture=tex)
        link(uvs, "", s, "UVs")
        samples[key] = s
    tint = node(mat, unreal.MaterialExpressionVectorParameter, -900, 900, parameter_name="Tint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    use_tex = node(mat, unreal.MaterialExpressionScalarParameter, -900, 1050, parameter_name="UseTexture",
                   default_value=1.0)
    flat = node(mat, unreal.MaterialExpressionVectorParameter, -900, 1200, parameter_name="FlatColour",
                default_value=unreal.LinearColor(0.5, 0.5, 0.5, 1))
    col = node(mat, unreal.MaterialExpressionMultiply, -600, 0)
    link(samples["Color"], "", col, "A")
    link(tint, "", col, "B")
    pick = node(mat, unreal.MaterialExpressionLinearInterpolate, -450, 0)
    link(flat, "", pick, "A")
    link(col, "", pick, "B")
    link(use_tex, "", pick, "Alpha")
    vc = node(mat, unreal.MaterialExpressionVertexColor, -600, 400)
    grime = node(mat, unreal.MaterialExpressionMultiply, -300, 0)
    link(pick, "", grime, "A")
    link(vc, "R", grime, "B")
    mel.connect_material_property(grime, "", unreal.MaterialProperty.MP_BASE_COLOR)
    nrm = node(mat, unreal.MaterialExpressionLinearInterpolate, -450, 300, const_a=0.0)
    flat_n = node(mat, unreal.MaterialExpressionConstant3Vector, -600, 300,
                  constant=unreal.LinearColor(0, 0, 1, 1))
    link(flat_n, "", nrm, "A")
    link(samples["Normal"], "", nrm, "B")
    link(use_tex, "", nrm, "Alpha")
    mel.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    rmin = node(mat, unreal.MaterialExpressionScalarParameter, -900, 1350, parameter_name="RoughMin",
                default_value=0.7)
    rgh = node(mat, unreal.MaterialExpressionLinearInterpolate, -450, 600, const_b=1.0)
    link(rmin, "", rgh, "A")
    link(samples["Rough"], "R", rgh, "Alpha")
    rpick = node(mat, unreal.MaterialExpressionLinearInterpolate, -300, 600)
    link(rmin, "", rpick, "A")
    link(rgh, "", rpick, "B")
    link(use_tex, "", rpick, "Alpha")
    mel.connect_material_property(rpick, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = node(mat, unreal.MaterialExpressionConstant, -300, 800, r=0.4)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_surface_instances(master):
    any_set = texture_set("Plaster007")
    for name, s in SURFACES.items():
        path = f"{ROOT}/MI_{name}"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)
        mi = assets.create_asset(f"MI_{name}", ROOT, unreal.MaterialInstanceConstant,
                                 unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, master)
        t = texture_set(s["set"]) if s["set"] else any_set
        mel.set_material_instance_texture_parameter_value(mi, "Color", t["color"])
        mel.set_material_instance_texture_parameter_value(mi, "Normal", t["normal"])
        mel.set_material_instance_texture_parameter_value(mi, "Rough", t["rough"])
        mel.set_material_instance_scalar_parameter_value(mi, "TileM", s.get("tile", 2.0))
        mel.set_material_instance_scalar_parameter_value(mi, "RoughMin", s["rough"])
        mel.set_material_instance_scalar_parameter_value(mi, "UseTexture", 1.0 if s["set"] else 0.0)
        if s["set"]:
            mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*s["tint"], 1))
        else:
            mel.set_material_instance_vector_parameter_value(mi, "FlatColour", unreal.LinearColor(*s["colour"], 1))
        eal.save_loaded_asset(mi)


def build_plant(name, p, prefix="M_Plant_"):
    """World-mapped two-scale variation between a dark and a light colour (bark furrows, needle clumps, hedge)."""
    mat = fresh_material(f"{prefix}{name}")
    # Drawn on Nanite instanced meshes: without these flags a -game run swaps in the default material.
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    wp = node(mat, unreal.MaterialExpressionWorldPosition, -1400, 0)
    m = node(mat, unreal.MaterialExpressionMultiply, -1250, 0, const_b=0.01 / p["scale_m"])
    link(wp, "", m, "A")
    xz = node(mat, unreal.MaterialExpressionComponentMask, -1100, 0, r=True, g=False, b=True, a=False)
    yz = node(mat, unreal.MaterialExpressionComponentMask, -1100, 150, r=False, g=True, b=True, a=False)
    link(m, "", xz, "")
    link(m, "", yz, "")
    tex_id = p.get("texture", "Ground054")
    t = texture_set(tex_id)
    s1 = node(mat, unreal.MaterialExpressionTextureSample, -900, 0, texture=t["rough"],
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, sampler_source=WRAP)
    s2 = node(mat, unreal.MaterialExpressionTextureSample, -900, 250, texture=t["rough"],
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, sampler_source=WRAP)
    link(xz, "", s1, "UVs")
    link(yz, "", s2, "UVs")
    avg = node(mat, unreal.MaterialExpressionLinearInterpolate, -700, 0, const_alpha=0.5)
    link(s1, "R", avg, "A")
    link(s2, "R", avg, "B")
    dark = node(mat, unreal.MaterialExpressionConstant3Vector, -700, 200, constant=unreal.LinearColor(*p["dark"], 1))
    light = node(mat, unreal.MaterialExpressionConstant3Vector, -700, 350, constant=unreal.LinearColor(*p["light"], 1))
    col = node(mat, unreal.MaterialExpressionLinearInterpolate, -450, 0)
    if "marks" in p:
        # Mostly light, with sharp dark marks where the noise peaks (birch lenticels and scars).
        link(light, "", col, "A")
        link(dark, "", col, "B")
        sharp = node(mat, unreal.MaterialExpressionSubtract, -600, 500, const_b=p["marks"])
        link(avg, "", sharp, "A")
        gain = node(mat, unreal.MaterialExpressionMultiply, -550, 500, const_b=8.0)
        link(sharp, "", gain, "A")
        marks = node(mat, unreal.MaterialExpressionSaturate, -500, 500)
        link(gain, "", marks, "")
        link(marks, "", col, "Alpha")
    else:
        link(dark, "", col, "A")
        link(light, "", col, "B")
        link(avg, "", col, "Alpha")
    if "crown" in p:
        # Up the tree the bark gives way to dark twigs: mesh-local height in cm.
        crown = p["crown"]
        lp = node(mat, unreal.MaterialExpressionLocalPosition, -900, 700)
        z = node(mat, unreal.MaterialExpressionComponentMask, -800, 700, r=False, g=False, b=True, a=False)
        link(lp, "", z, "")
        dz = node(mat, unreal.MaterialExpressionSubtract, -700, 700, const_b=crown["from_cm"])
        link(z, "", dz, "A")
        up = node(mat, unreal.MaterialExpressionMultiply, -600, 700, const_b=1.0 / (crown["to_cm"] - crown["from_cm"]))
        link(dz, "", up, "A")
        upper = node(mat, unreal.MaterialExpressionSaturate, -500, 700)
        link(up, "", upper, "")
        twig = node(mat, unreal.MaterialExpressionConstant3Vector, -500, 850,
                    constant=unreal.LinearColor(*crown["colour"], 1))
        tree = node(mat, unreal.MaterialExpressionLinearInterpolate, -350, 0)
        link(col, "", tree, "A")
        link(twig, "", tree, "B")
        link(upper, "", tree, "Alpha")
        col = tree
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionConstant, -450, 300, r=p["rough"])
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = node(mat, unreal.MaterialExpressionConstant, -450, 400, r=0.3)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_cover(name, c):
    mat = fresh_material(f"M_Cover_{name}")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    lp = node(mat, unreal.MaterialExpressionLocalPosition, -1200, 0)
    z = node(mat, unreal.MaterialExpressionComponentMask, -1100, 0, r=False, g=False, b=True, a=False)
    link(lp, "", z, "")
    up = node(mat, unreal.MaterialExpressionMultiply, -1000, 0, const_b=1.0 / c["height_cm"])
    link(z, "", up, "A")
    t = node(mat, unreal.MaterialExpressionSaturate, -900, 0)
    link(up, "", t, "")
    root = node(mat, unreal.MaterialExpressionConstant3Vector, -900, 150, constant=unreal.LinearColor(*c["root"], 1))
    tip = node(mat, unreal.MaterialExpressionConstant3Vector, -900, 300, constant=unreal.LinearColor(*c["tip"], 1))
    col = node(mat, unreal.MaterialExpressionLinearInterpolate, -700, 0)
    link(root, "", col, "A")
    link(tip, "", col, "B")
    link(t, "", col, "Alpha")
    rnd = node(mat, unreal.MaterialExpressionPerInstanceRandom, -900, 450)
    shade = node(mat, unreal.MaterialExpressionLinearInterpolate, -700, 450, const_a=0.72, const_b=1.18)
    link(rnd, "", shade, "Alpha")
    tinted = node(mat, unreal.MaterialExpressionMultiply, -500, 0)
    link(col, "", tinted, "A")
    link(shade, "", tinted, "B")
    mel.connect_material_property(tinted, "", unreal.MaterialProperty.MP_BASE_COLOR)
    nrm = node(mat, unreal.MaterialExpressionConstant3Vector, -500, 200, constant=unreal.LinearColor(0, 0, 1, 1))
    mel.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    rough = node(mat, unreal.MaterialExpressionConstant, -500, 300, r=0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = node(mat, unreal.MaterialExpressionConstant, -500, 400, r=0.25)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    fade = node(mat, unreal.MaterialExpressionPerInstanceFadeAmount, -900, 650)
    dither = node(mat, unreal.MaterialExpressionMaterialFunctionCall, -600, 650)
    dither.set_material_function(unreal.load_asset(
        "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"))
    # The fade amount is 1 while the clump is fully shown and falls to 0 at the far cull distance (checked in game).
    link(fade, "", dither, "Alpha Threshold")
    mel.connect_material_property(dither, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


# Ground decals (#293, ContentionDressing.h FDecal): procedural shapes over the decal's own UVs, broken up by a CC0 noise
# mask. colour = (centre, edge); rough; opacity peak. The C++ side loads M_Decal_<kind>.
DECALS = {
    "crater": {"centre": (0.055, 0.046, 0.036), "edge": (0.13, 0.108, 0.082), "rough": 0.7, "opacity": 0.95},
    "scorch": {"centre": (0.030, 0.027, 0.024), "edge": (0.06, 0.055, 0.048), "rough": 0.9, "opacity": 0.6},
    "ruts":   {"centre": (0.035, 0.028, 0.020), "edge": (0.06, 0.05, 0.035), "rough": 0.25, "opacity": 0.9},
    "mud":    {"centre": (0.075, 0.058, 0.040), "edge": (0.11, 0.088, 0.062), "rough": 0.3, "opacity": 0.75},
    "plot":   {"centre": (0.050, 0.036, 0.024), "edge": (0.075, 0.055, 0.036), "rough": 0.8, "opacity": 0.9},
}


def build_decal(kind, d):
    mat = fresh_material(f"M_Decal_{kind}")
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -1600, 0)

    def n(cls, x, y, **props):
        return node(mat, cls, x, y, **props)

    def op(cls, x, y, a, b=None, a_out="", **props):
        e = n(cls, x, y, **props)
        link(a, a_out, e, "A")
        if b is not None:
            link(b, "", e, "B")
        return e

    def sat(x, y, a):
        e = n(unreal.MaterialExpressionSaturate, x, y)
        link(a, "", e, "")
        return e

    noise_uv = op(unreal.MaterialExpressionMultiply, -1400, 400, uv, const_b=1.7)
    t = texture_set("Ground054")
    noise = n(unreal.MaterialExpressionTextureSample, -1200, 400, texture=t["rough"],
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, sampler_source=WRAP)
    link(noise_uv, "", noise, "UVs")
    jitter = op(unreal.MaterialExpressionSubtract, -1000, 400, noise, a_out="R", const_b=0.5)
    centred = op(unreal.MaterialExpressionSubtract, -1400, 0, uv, const_b=0.5)
    r = op(unreal.MaterialExpressionMultiply, -1200, 0, centred, const_b=2.0)
    length = n(unreal.MaterialExpressionLength, -1100, 0)
    link(r, "", length, "")
    rr = op(unreal.MaterialExpressionAdd, -950, 0, length, op(unreal.MaterialExpressionMultiply, -1000, 200, jitter,
                                                                const_b=0.35))
    u = n(unreal.MaterialExpressionComponentMask, -1400, 700, r=True, g=False, b=False, a=False)
    v = n(unreal.MaterialExpressionComponentMask, -1400, 850, r=False, g=True, b=False, a=False)
    link(uv, "", u, "")
    link(uv, "", v, "")
    if kind in ("crater", "scorch", "mud"):
        # Radial: solid inside, ragged edge.
        edge = 0.55 if kind == "crater" else 0.35
        mask = sat(-800, 0, op(unreal.MaterialExpressionMultiply, -850, 0,
                               op(unreal.MaterialExpressionSubtract, -900, 0, n(unreal.MaterialExpressionConstant, -950, 100, r=1.0), rr),
                               const_b=1.0 / edge))
        tone = sat(-800, 200, op(unreal.MaterialExpressionMultiply, -850, 200, rr, const_b=1.25))
    elif kind == "ruts":
        # Two wheel tracks along the length (decal Z = texture U), soft at the strip's ends.
        def track(x, y, centre):
            dv = n(unreal.MaterialExpressionAbs, x, y)
            link(op(unreal.MaterialExpressionSubtract, x - 50, y, v, const_b=centre), "", dv, "")
            return sat(x + 100, y, op(unreal.MaterialExpressionMultiply, x + 50, y,
                                      op(unreal.MaterialExpressionSubtract, x + 25, y, n(unreal.MaterialExpressionConstant, x, y + 60, r=0.11), dv),
                                      const_b=14.0))
        both = op(unreal.MaterialExpressionMax, -700, 700, track(-950, 700, 0.27), track(-950, 900, 0.73))
        ends = sat(-800, 1100, op(unreal.MaterialExpressionMultiply, -850, 1100,
                                  op(unreal.MaterialExpressionMin, -900, 1100, u,
                                     op(unreal.MaterialExpressionSubtract, -950, 1150, n(unreal.MaterialExpressionConstant, -1000, 1150, r=1.0), u)),
                                  const_b=6.0))
        ragged = sat(-650, 400, op(unreal.MaterialExpressionAdd, -700, 400, both, jitter))
        mask = op(unreal.MaterialExpressionMultiply, -600, 700, ragged, ends)
        tone = sat(-800, 200, op(unreal.MaterialExpressionAdd, -850, 200, jitter, const_b=0.5))
    else:  # plot: a dug rectangle with rows across it
        m1 = op(unreal.MaterialExpressionMin, -1000, 700, u, op(unreal.MaterialExpressionSubtract, -1050, 750,
                                                                 n(unreal.MaterialExpressionConstant, -1100, 750, r=1.0), u))
        m2 = op(unreal.MaterialExpressionMin, -1000, 900, v, op(unreal.MaterialExpressionSubtract, -1050, 950,
                                                                 n(unreal.MaterialExpressionConstant, -1100, 950, r=1.0), v))
        mask = sat(-800, 700, op(unreal.MaterialExpressionMultiply, -850, 700, op(unreal.MaterialExpressionMin, -900, 800, m1, m2),
                                 const_b=10.0))
        rows = n(unreal.MaterialExpressionSine, -900, 200, period=1.0)
        link(op(unreal.MaterialExpressionMultiply, -1000, 200, u, const_b=9.0), "", rows, "")
        tone = sat(-800, 200, op(unreal.MaterialExpressionAdd, -850, 200, op(unreal.MaterialExpressionMultiply, -870, 250, rows,
                                                                              const_b=0.5), const_b=0.5))
    centre = n(unreal.MaterialExpressionConstant3Vector, -600, 300, constant=unreal.LinearColor(*d["centre"], 1))
    rim = n(unreal.MaterialExpressionConstant3Vector, -600, 450, constant=unreal.LinearColor(*d["edge"], 1))
    col = n(unreal.MaterialExpressionLinearInterpolate, -400, 300)
    link(centre, "", col, "A")
    link(rim, "", col, "B")
    link(tone, "", col, "Alpha")
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(n(unreal.MaterialExpressionConstant, -400, 600, r=d["rough"]), "",
                                  unreal.MaterialProperty.MP_ROUGHNESS)
    opacity = op(unreal.MaterialExpressionMultiply, -400, 0, mask, const_b=d["opacity"])
    mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def import_meshes(plants):
    files = sorted(glob.glob(os.path.join(MESH_SRC, "*.fbx")))
    if not files:
        raise SystemExit(f"no FBX in {MESH_SRC}: run tools/unreal/dressing_meshes.py in Blender first")
    for f in files:
        name = "SM_" + os.path.splitext(os.path.basename(f))[0]
        sm = import_file(f, MESH_DIR, name)
        if not isinstance(sm, unreal.StaticMesh):
            raise RuntimeError(f"{f} did not import as a static mesh ({type(sm)})")
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", not name[3:].startswith(COVER_MESHES))
        sm.set_editor_property("nanite_settings", ns)
        # Our plants and hedges: bind slots by name. Poly Haven props keep their imported materials.
        # (The static_materials array hands back struct copies: setting a field on one changes nothing. set_material.)
        mats = sm.get_editor_property("static_materials")
        for i, m in enumerate(mats):
            slot = str(m.get_editor_property("material_slot_name"))
            if slot in plants:
                sm.set_material(i, plants[slot])
            elif slot in PH_SLOTS:
                sm.set_material(i, plants[PH_SLOTS[slot]])
        unreal.EditorStaticMeshLibrary.remove_collisions(sm)
        eal.save_loaded_asset(sm)
        bounds = sm.get_bounding_box()
        print(f"CONTENTION dressing mesh {name}: {len(mats)} slots, "
              f"height {(bounds.max.z - bounds.min.z) / 100.0:.2f} m")


master = build_surface_master()
build_surface_instances(master)
plants = {name: build_plant(name, p) for name, p in PLANTS.items()}
plants.update({name: build_plant(name, p, "M_Prop_") for name, p in PROPS.items()})
plants.update({name: build_cover(name, c) for name, c in COVER.items()})
for kind, d in DECALS.items():
    build_decal(kind, d)
import_meshes(plants)
# The importer also makes material and texture assets for each mesh's own slots (the Poly Haven props use theirs): save
# them all, or the meshes point at packages that are not on disk.
eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
print("CONTENTION dressing assets ready:", ROOT)
