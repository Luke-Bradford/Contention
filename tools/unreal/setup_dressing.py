"""Build the map-dressing assets (#222) by script (CLAUDE.md rule 5): materials for buildings, walls and plants, and the
meshes made by tools/unreal/dressing_meshes.py. AContentionMapView places them at run time from the sim's grid and
data/maps/<map>/dressing.json (ContentionDressing.h); nothing is placed in the level by hand.

Run headless from the repo root, after the Blender step:
  D:/Tools/blender-5.3.0-windows-x64/blender.exe -b -P tools/unreal/dressing_meshes.py -- --out Saved/Dressing
  set CONTENTION_CC0=D:/Tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="tools/unreal/setup_dressing.py" -unattended

Creates, under /Game/Environment/Dressing (Content/ lives in Perforce, never git):
  Textures/   CC0 ambientCG sets (brick, plaster, stone, roof tiles, boards, concrete, metal, leaves)
  M_Surface   master material: one CC0 set, tiled in metres along the mesh UVs (the building and wall meshes the
              game builds carry metric UVs), tinted, darkened by vertex colour red (grime at plinths, eaves shadow)
  MI_*        one instance per surface in SURFACES below (the C++ side loads them by these names)
  M_Plant_*   bark, needles, dry leaves, hedge: world-position-mapped, so Blender UVs do not matter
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
# lowest roughness. Names are the C++ contract (ContentionDressing.h, SurfaceName).
SURFACES = {
    "Plaster":      {"set": "Plaster007", "tile": 3.0, "tint": (1.0, 1.0, 1.0), "rough": 0.8},
    "PlasterOld":   {"set": "PaintedPlaster017", "tile": 3.0, "tint": (1.0, 1.0, 1.0), "rough": 0.8},
    "Whitewash":    {"set": "Plaster001", "tile": 3.0, "tint": (0.95, 0.95, 0.93), "rough": 0.85},
    "Brick":        {"set": "Bricks105", "tile": 2.0, "tint": (0.85, 0.85, 0.85), "rough": 0.8},
    "BrickRed":     {"set": "Bricks106A", "tile": 1.6, "tint": (0.8, 0.8, 0.8), "rough": 0.8},
    "Fieldstone":   {"set": "Rock063", "tile": 2.5, "tint": (0.85, 0.83, 0.8), "rough": 0.8},
    "RoofTiles":    {"set": "RoofingTiles012A", "tile": 2.5, "tint": (0.75, 0.62, 0.55), "rough": 0.6},
    "RoofSheet":    {"set": "MetalPlates013", "tile": 2.0, "tint": (0.40, 0.41, 0.40), "rough": 0.7},
    "RoofRust":     {"set": "Metal064", "tile": 3.0, "tint": (0.55, 0.42, 0.35), "rough": 0.7},
    "ChurchRoof":   {"set": "Metal027", "tile": 3.0, "tint": (0.30, 0.38, 0.34), "rough": 0.5},
    "Boards":       {"set": "Wood098", "tile": 2.0, "tint": (0.28, 0.25, 0.22), "rough": 0.8},
    "Door":         {"set": "Wood099", "tile": 1.5, "tint": (0.55, 0.42, 0.32), "rough": 0.7},
    "Concrete":     {"set": "Concrete046", "tile": 3.0, "tint": (0.75, 0.75, 0.73), "rough": 0.8},
    "Frame":        {"set": "Plaster002", "tile": 1.0, "tint": (1.1, 1.1, 1.08), "rough": 0.5},
    "Glass":        {"set": None, "colour": (0.012, 0.014, 0.016), "rough": 0.08},
    "Opening":      {"set": None, "colour": (0.006, 0.006, 0.006), "rough": 1.0},
    "Stone":        {"set": "Rock064", "tile": 1.5, "tint": (0.7, 0.7, 0.68), "rough": 0.7},
}

# Plant materials: base colour from two noise scales of a CC0 mask, world-mapped. Slot names from dressing_meshes.py.
PLANTS = {
    "bark":       {"dark": (0.05, 0.045, 0.04), "light": (0.16, 0.145, 0.125), "scale_m": 0.7, "rough": 0.85},
    "bark_birch": {"dark": (0.05, 0.05, 0.05), "light": (0.55, 0.54, 0.50), "scale_m": 0.5, "rough": 0.7},
    "bark_pine":  {"dark": (0.12, 0.05, 0.025), "light": (0.35, 0.15, 0.06), "scale_m": 0.6, "rough": 0.8},
    "needles":    {"dark": (0.006, 0.011, 0.005), "light": (0.022, 0.032, 0.013), "scale_m": 1.3, "rough": 0.75},
    "leaves_dry": {"dark": (0.035, 0.018, 0.008), "light": (0.10, 0.055, 0.025), "scale_m": 0.8, "rough": 0.8},
    "hedge":      {"dark": (0.012, 0.028, 0.008), "light": (0.06, 0.085, 0.03), "scale_m": 0.9, "rough": 0.85,
                   "texture": "ScatteredLeaves009"},
    "stone":      {"dark": (0.18, 0.18, 0.17), "light": (0.38, 0.38, 0.36), "scale_m": 0.5, "rough": 0.75},
}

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


def build_plant(name, p):
    """World-mapped two-scale variation between a dark and a light colour (bark furrows, needle clumps, hedge)."""
    mat = fresh_material(f"M_Plant_{name}")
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
    link(dark, "", col, "A")
    link(light, "", col, "B")
    link(avg, "", col, "Alpha")
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(mat, unreal.MaterialExpressionConstant, -450, 300, r=p["rough"])
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = node(mat, unreal.MaterialExpressionConstant, -450, 400, r=0.3)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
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
        ns.set_editor_property("enabled", True)
        sm.set_editor_property("nanite_settings", ns)
        # Our plants and hedges: bind slots by name. Poly Haven props keep their imported materials.
        # (The static_materials array hands back struct copies: setting a field on one changes nothing. set_material.)
        mats = sm.get_editor_property("static_materials")
        for i, m in enumerate(mats):
            slot = str(m.get_editor_property("material_slot_name"))
            if slot in plants:
                sm.set_material(i, plants[slot])
        unreal.EditorStaticMeshLibrary.remove_collisions(sm)
        eal.save_loaded_asset(sm)
        bounds = sm.get_bounding_box()
        print(f"CONTENTION dressing mesh {name}: {len(mats)} slots, "
              f"height {(bounds.max.z - bounds.min.z) / 100.0:.2f} m")


master = build_surface_master()
build_surface_instances(master)
plants = {name: build_plant(name, p) for name, p in PLANTS.items()}
import_meshes(plants)
# The importer also makes material and texture assets for each mesh's own slots (the Poly Haven props use theirs): save
# them all, or the meshes point at packages that are not on disk.
eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
print("CONTENTION dressing assets ready:", ROOT)
