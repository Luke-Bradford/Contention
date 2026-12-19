"""Import map 01's 11 buildings from Codex run 20 (#683) for AContentionMapView to draw at the intact state.

Run headless from the repo root, in the background (it imports 11 meshes with three LODs and 35 textures; a tool timeout
would kill the editor, review-lessons 21):
  set CONTENTION_BUILDINGS_R20=D:/Contention/work/assets-r20-map01-buildings   (the folder with manifest.json; this is the default)
  set CONTENTION_BUILDINGS_FORCE=1     (optional: import meshes and textures that already exist again)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/setup_buildings_r20.py"

Writes under /Game/Environment/Buildings/ (Content/ lives in Perforce, never git). A re-run keeps the meshes and textures
that exist (FORCE re-imports them in place) and rebuilds the master material and the instances, so nothing is duplicated:
  Meshes/SM_<id>          LOD0 of the run (Nanite on) with its lod1 and lod2 files as LOD 1 and 2 (the conventional fallback
                          chain). The pivot is the footprint's area centroid at ground level, the yaw is baked. Window_NN
                          sockets, one per pane of glass (#708, building_sockets.py), on kept meshes too.
  Textures/T_B_<set>_<BC|N|ORM>   the eight shared sets (BC sRGB, N normal map with green flipped, ORM linear masks)
  Textures/T_B_<id>_Ageing        the building's ageing mask: linear, clamp, UV1 (R dirt and runoff, G moss, B repairs)
  Materials/M_Building    the opaque master (UNREAL.md "Master material": shared base x vertex tint, dirt, moss, repairs,
                          Wetness); parameters BC, N, ORM, Ageing, Tint, Wetness
  Materials/MI_B_<id>_<set>  one instance per building and shared set, set on the mesh slot of that set's name
The GLBs are first rewritten without their texture references (ruin_kit.strip_glb) into CONTENTION_BUILDINGS_STAGE (default D:/Contention/work/683/glb), so the importer
makes no textures or materials of its own. A mesh whose imported size differs from the file's by more than 5 cm (axes
compared sorted) stops the run.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_r20  # noqa: E402  (this folder: pure rules and tests)
import building_sockets  # noqa: E402  (this folder: the Window_ sockets, #708)
import level_rig  # noqa: E402  (this folder)
import ruin_kit  # noqa: E402  (this folder: strip_glb)

SOURCE = os.environ.get("CONTENTION_BUILDINGS_R20", "D:/Contention/work/assets-r20-map01-buildings")
FORCE = os.environ.get("CONTENTION_BUILDINGS_FORCE", "0") == "1"
STAGE = os.environ.get("CONTENTION_BUILDINGS_STAGE", "D:/Contention/work/683/glb")   # the image-free GLB copies
ROOT = "/Game/Environment/Buildings"
DIRT_COLOUR = (0.11, 0.10, 0.085)    # #695: rain streaks must be darker than a pale render (UNREAL.md's (0.46, 0.37, 0.30) matched its colour)
MOSS_COLOUR = (0.047, 0.070, 0.025)
DIRT_GAIN, MOSS_GAIN, REPAIR_GAIN = 1.7, 1.5, 0.9
WET_DARKEN, WET_ROUGHNESS = 0.18, 0.33
# #692: roofs read as blur when the ageing mask (one 2K UV1 island per roof) carries their stains. On the roof sets the master swaps
# it, by RoofDetail, for building_weather.py's tiling weathering in world XY (WeatherTile, one repeat every
# building_r20.WEATHER_REPEAT_M metres), and ClayTile's tile courses get one tone per tile (TileTone on UV0, ToneAmount).
WEATHER_DIR = os.environ.get("CONTENTION_BUILDINGS_WEATHER", "D:/Contention/work/692/tex")   # python building_weather.py <dir> writes them
ROOF_DETAIL = {"ClayTile": (0.8, 1.0), "ProfileSheet": (0.5, 0.0)}   # set -> (RoofDetail, ToneAmount)
ROOF_DARKEN, ROOF_MOSS_GAIN, TONE_LOW, TONE_SPAN, GRAIN_LOW, GRAIN_SPAN = 0.38, 0.65, 0.68, 0.6, 0.88, 0.24

# #695: building_age.py writes, per building, <id>_Ageing.png (R dirt, G moss, B repairs) and <id>_Ageing2.png (R coat off, G faded, B soot)
# from the building's own geometry into the GLB's UV1 charts; they are imported as T_B_<id>_Age and T_B_<id>_Age2.
AGE_DIR = os.environ.get("CONTENTION_BUILDINGS_AGE", "D:/Contention/work/695/masks")
FORCE_AGE = os.environ.get("CONTENTION_BUILDINGS_FORCE_AGE", "0") == "1"
BRICK_COLOUR = (0.13, 0.075, 0.055)    # what shows where the render has come off (linear)
SOOT_COLOUR = (0.012, 0.011, 0.010)
GLASS_DARK, GLASS_ROUGHNESS = (0.006, 0.026), 0.3    # the dark room behind the pane, by a per-window hash; a smooth pane

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)
SAMPLERS = unreal.MaterialSamplerType


def log(text):
    unreal.log(f"CONTENTION buildings: {text}")


def import_file(path, folder, name, cls):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=path, destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, cls)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} {cls.__name__} assets, expected 1")
    return found[0]


def texture(rel, name, kind, force=False):
    path = f"{ROOT}/Textures/{name}"
    if eal.does_asset_exist(path) and not FORCE and not force:
        return unreal.load_asset(path)
    tex = import_file(os.path.join(SOURCE, rel), f"{ROOT}/Textures", name, unreal.Texture2D)
    if kind == "colour":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
    elif kind == "normal":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False,
                       flip_green_channel=True)
    elif kind == "ageing":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False,
                       address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    else:
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    tex.modify(True)
    eal.save_loaded_asset(tex, False)
    return tex


class Graph:
    def __init__(self, mat):
        self.mat, self.y = mat, 0

    def node(self, cls, x=-600, **props):
        e = mel.create_material_expression(self.mat, cls, x, self.y)
        self.y += 200
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.mat.get_name()}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def new_asset(folder, name, cls, factory):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, folder, cls, factory)


def _saturate(g, src):
    m = g.node(unreal.MaterialExpressionSaturate, x=-300)
    g.link(src, "", m, "")
    return m


def _one_minus(g, src):
    m = g.node(unreal.MaterialExpressionOneMinus, x=-300)
    g.link(src, "", m, "")
    return m


def _plus(g, src, value):
    m = g.node(unreal.MaterialExpressionAdd, x=-300, const_b=value)
    g.link(src, "", m, "A")
    return m


def _minus(g, src, value):
    m = g.node(unreal.MaterialExpressionSubtract, x=-300, const_b=value)
    g.link(src, "", m, "A")
    return m


def build_master(defaults):
    """Opaque (Nanite has no translucency): UNREAL.md's recipe. Dirt and moss lerp the colour, repairs multiply it by
    the set's Tint, Wetness darkens porous (dirty) surfaces and lowers their roughness."""
    mat = new_asset(f"{ROOT}/Materials", "M_Building", unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, used_with_nanite=True, used_with_instanced_static_meshes=True)
    g = Graph(mat)
    TS = unreal.MaterialExpressionTextureSampleParameter2D
    # A texture parameter's default must be a texture of the node's sampler type, or the material does not compile.
    base = g.node(TS, parameter_name="BC", sampler_type=SAMPLERS.SAMPLERTYPE_COLOR, texture=defaults["BC"])
    normal = g.node(TS, parameter_name="N", sampler_type=SAMPLERS.SAMPLERTYPE_NORMAL, texture=defaults["N"])
    orm = g.node(TS, parameter_name="ORM", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["ORM"])
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    ageing = g.node(TS, parameter_name="Ageing", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["Ageing"])
    g.link(uv1, "", ageing, "UVs")
    ageing2 = g.node(TS, parameter_name="Ageing2", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["Ageing"])
    g.link(uv1, "", ageing2, "UVs")
    uv0 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
    world = g.node(unreal.MaterialExpressionWorldPosition)
    world_xy = g.node(unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False)
    g.link(world, "", world_xy, "")
    world_uv = g.node(unreal.MaterialExpressionMultiply, const_b=1.0 / (building_r20.WEATHER_REPEAT_M * 100.0))
    g.link(world_xy, "", world_uv, "A")
    weather_xy = g.node(TS, parameter_name="WeatherTile", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["WeatherTile"])
    g.link(world_uv, "", weather_xy, "UVs")
    # #695: walls sample the same tiling weathering from three sides of the world (x, y, z) by the surface normal, so the fine grain that
    # breaks up the geometry masks has no stretch on a wall; roofs keep the plan-view sample.
    wuv = {}
    for name, (a, b) in (("yz", ("g", "b")), ("xz", ("r", "b"))):
        m = g.node(unreal.MaterialExpressionComponentMask, **{"r": a == "r", "g": "g" in (a, b), "b": b == "b", "a": False})
        g.link(world, "", m, "")
        mul = g.node(unreal.MaterialExpressionMultiply, const_b=1.0 / (building_r20.WEATHER_REPEAT_M * 100.0))
        g.link(m, "", mul, "A")
        wuv[name] = mul
    nrm_w = g.node(unreal.MaterialExpressionVertexNormalWS)
    nrm_abs = g.node(unreal.MaterialExpressionAbs)
    g.link(nrm_w, "", nrm_abs, "")
    nrm_pow = g.node(unreal.MaterialExpressionPower, const_exponent=4.0)
    g.link(nrm_abs, "", nrm_pow, "Base")
    nrm_sum = g.node(unreal.MaterialExpressionDotProduct)
    ones3 = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(1, 1, 1, 1))
    g.link(nrm_pow, "", nrm_sum, "A")
    g.link(ones3, "", nrm_sum, "B")
    nrm_w3 = g.node(unreal.MaterialExpressionDivide)
    g.link(nrm_pow, "", nrm_w3, "A")
    g.link(nrm_sum, "", nrm_w3, "B")
    tri = None
    for axis, uvnode, (r, gg, b) in (("x", wuv["yz"], (1, 0, 0)), ("y", wuv["xz"], (0, 1, 0)), ("z", world_uv, (0, 0, 1))):
        smp = g.node(TS, parameter_name="WeatherTile" + axis.upper(), sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["WeatherTile"])
        g.link(uvnode, "", smp, "UVs")
        wm = g.node(unreal.MaterialExpressionComponentMask, r=bool(r), g=bool(gg), b=bool(b), a=False)
        g.link(nrm_w3, "", wm, "")
        term = g.node(unreal.MaterialExpressionMultiply)
        g.link(smp, "RGB", term, "A")
        g.link(wm, "", term, "B")
        if tri is None:
            tri = term
        else:
            acc = g.node(unreal.MaterialExpressionAdd)
            g.link(tri, "", acc, "A")
            g.link(term, "", acc, "B")
            tri = acc
    roof = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="RoofDetail", default_value=0.0)
    roof_flag = g.node(unreal.MaterialExpressionSaturate)
    roof_x10 = g.node(unreal.MaterialExpressionMultiply, const_b=10.0)
    g.link(roof, "", roof_x10, "A")
    g.link(roof_x10, "", roof_flag, "")
    wd = g.node(unreal.MaterialExpressionLinearInterpolate)
    g.link(tri, "", wd, "A")
    g.link(weather_xy, "RGB", wd, "B")
    g.link(roof_flag, "", wd, "Alpha")
    wd_r, wd_g, wd_b = (g.node(unreal.MaterialExpressionComponentMask, r=c == 0, g=c == 1, b=c == 2, a=False) for c in range(3))
    for c, node in enumerate((wd_r, wd_g, wd_b)):
        g.link(wd, "", node, "")
    tone = g.node(TS, parameter_name="TileTone", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["TileTone"])
    g.link(uv0, "", tone, "UVs")
    tone_amount = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="ToneAmount", default_value=0.0)
    vertex = g.node(unreal.MaterialExpressionVertexColor)
    tint = g.node(unreal.MaterialExpressionVectorParameter, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    wet = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="Wetness", default_value=0.0)
    ones = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(1, 1, 1, 1))
    ones_s = g.node(unreal.MaterialExpressionConstant, r=1.0)
    zero_s = g.node(unreal.MaterialExpressionConstant, r=0.0)
    dirt_colour = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*DIRT_COLOUR, 1))
    moss_colour = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*MOSS_COLOUR, 1))

    def scaled(src, out, gain):
        m = g.node(unreal.MaterialExpressionMultiply, x=-450, const_b=gain)
        g.link(src, out, m, "A")
        return m

    def g_mul(chan, alpha):
        m = g.node(unreal.MaterialExpressionMultiply, x=-450)
        g.link(chan, "", m, "A")
        g.link(alpha, "", m, "B")
        return m

    def lerp(a, a_out, b, b_out, alpha, alpha_out):
        m = g.node(unreal.MaterialExpressionLinearInterpolate, x=-300)
        g.link(a, a_out, m, "A")
        g.link(b, b_out, m, "B")
        g.link(alpha, alpha_out, m, "Alpha")
        return m

    # Colour factor from the tile tones (ClayTile) and the fine grain (roof sets): 1 where RoofDetail and ToneAmount are 0.
    tone_f = g.node(unreal.MaterialExpressionAdd, x=-450, const_b=TONE_LOW)
    g.link(scaled(tone, "R", TONE_SPAN), "", tone_f, "A")
    tone_mix = lerp(ones_s, "", tone_f, "", tone_amount, "")
    grain_f = g.node(unreal.MaterialExpressionAdd, x=-450, const_b=GRAIN_LOW)
    g.link(scaled(wd_b, "", GRAIN_SPAN), "", grain_f, "A")
    grain_mix = lerp(ones_s, "", grain_f, "", roof, "")
    # Roof stains darken the roof's own colour (a pale brown film on slate reads as a pale cloud), by the weathering's R.
    stain = g.node(unreal.MaterialExpressionOneMinus, x=-450)
    g.link(scaled(g_mul(wd_r, roof), "", ROOF_DARKEN), "", stain, "")
    toned0 = g.node(unreal.MaterialExpressionMultiply, x=-400)
    g.link(tone_mix, "", toned0, "A")
    g.link(grain_mix, "", toned0, "B")
    toned = g.node(unreal.MaterialExpressionMultiply, x=-400)
    g.link(toned0, "", toned, "A")
    g.link(stain, "", toned, "B")
    tinted = g.node(unreal.MaterialExpressionMultiply, x=-450)
    g.link(base, "RGB", tinted, "A")
    g.link(vertex, "", tinted, "B")
    tinted2 = g.node(unreal.MaterialExpressionMultiply, x=-400)
    g.link(tinted, "", tinted2, "A")
    g.link(toned, "", tinted2, "B")
    # Stains and growth: the building's mask on walls, the tiling weathering on roofs.
    # #695: the masks say where (from the building's geometry); the tiling grain `edge` breaks their edges up at a fine scale.
    edge = g.node(unreal.MaterialExpressionAdd, x=-450, const_b=0.55)
    g.link(scaled(wd_r, "", 0.9), "", edge, "A")
    sat = lambda src: _saturate(g, src)
    dirt_wall = sat(g_mul(scaled(ageing, "R", DIRT_GAIN), edge))
    dirt_w = lerp(dirt_wall, "", zero_s, "", roof, "")
    moss_wall = sat(g_mul(scaled(ageing, "G", MOSS_GAIN), edge))
    moss_roof = sat(scaled(g_mul(scaled(ageing, "G", 1.0), _plus(g, scaled(wd_g, "", 1.4), 0.45)), "", ROOF_MOSS_GAIN))
    moss_w = lerp(moss_wall, "", moss_roof, "", roof, "")
    dirty = lerp(tinted2, "", dirt_colour, "", dirt_w, "")
    mossy = lerp(dirty, "", moss_colour, "", moss_w, "")
    repair = lerp(ones, "", tint, "", scaled(ageing, "B", REPAIR_GAIN), "")
    mended = g.node(unreal.MaterialExpressionMultiply, x=-250)
    g.link(mossy, "", mended, "A")
    g.link(repair, "", mended, "B")
    # Uneven coat (#695): faded patches lighten, bare patches show the brick under the render, soot blackens.
    chalk = g.node(unreal.MaterialExpressionAdd, x=-250, const_b=0.02)
    g.link(scaled(mended, "", 1.22), "", chalk, "A")
    faded = lerp(mended, "", chalk, "", scaled(ageing2, "G", 0.7), "")
    brick = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*BRICK_COLOUR, 1))
    brick_var = g.node(unreal.MaterialExpressionAdd, x=-250, const_b=0.65)
    g.link(scaled(wd_b, "", 0.7), "", brick_var, "A")
    brick_col = g.node(unreal.MaterialExpressionMultiply, x=-250)
    g.link(brick, "", brick_col, "A")
    g.link(brick_var, "", brick_col, "B")
    bare = g.node(unreal.MaterialExpressionSubtract, x=-250)
    g.link(ageing2, "R", bare, "A")
    g.link(scaled(_one_minus(g, wd_r), "", 0.5), "", bare, "B")
    bare_w = sat(scaled(bare, "", 2.5))
    exposed = lerp(faded, "", brick_col, "", bare_w, "")
    soot_colour = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*SOOT_COLOUR, 1))
    soot_edge = g.node(unreal.MaterialExpressionAdd, x=-250, const_b=0.5)
    g.link(scaled(wd_r, "", 0.6), "", soot_edge, "A")
    sooted = lerp(exposed, "", soot_colour, "", sat(g_mul(scaled(ageing2, "B", 0.95), soot_edge)), "")
    # Wetness x runoff (ageing R): the wet weight of a porous, stained surface.
    weight = g.node(unreal.MaterialExpressionMultiply, x=-450)
    g.link(wet, "", weight, "A")
    g.link(ageing, "R", weight, "B")
    darken = g.node(unreal.MaterialExpressionOneMinus, x=-300)
    g.link(scaled(weight, "", WET_DARKEN), "", darken, "")
    wetted = g.node(unreal.MaterialExpressionMultiply, x=-150)
    g.link(sooted, "", wetted, "A")
    g.link(darken, "", wetted, "B")
    wet_rough = g.node(unreal.MaterialExpressionConstant, r=WET_ROUGHNESS)
    rough = lerp(orm, "G", wet_rough, "", weight, "")
    # Glass (#695): a smooth pane over a dark room (each window's own brightness from a hash of where it is; a few are lit
    # curtains). GlassMix is 1 on the OpaqueGlazing instance only: the sky and the street show in the pane through the reflections.
    glass = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="GlassMix", default_value=0.0)
    cell = g.node(unreal.MaterialExpressionFloor)
    cellscale = g.node(unreal.MaterialExpressionMultiply)
    g.link(world, "", cellscale, "A")
    cell_k = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.8, 0.8, 0.667, 1))
    g.link(cell_k, "", cellscale, "B")
    g.link(cellscale, "", cell, "")
    cell_id = g.node(unreal.MaterialExpressionDotProduct)
    cell_w = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(1.0, 7.3, 3.1, 1))
    g.link(cell, "", cell_id, "A")
    g.link(cell_w, "", cell_id, "B")
    sine = g.node(unreal.MaterialExpressionSine)
    g.link(scaled(cell_id, "", 1.7), "", sine, "")
    hsh = g.node(unreal.MaterialExpressionFrac)
    g.link(scaled(sine, "", 43758.5453), "", hsh, "")
    lo, hi = GLASS_DARK
    room = g.node(unreal.MaterialExpressionAdd, x=-250, const_b=lo)
    g.link(scaled(g_mul(hsh, hsh), "", hi - lo), "", room, "A")
    curtain_w = sat(scaled(_minus(g, hsh, 0.86), "", 50.0))
    room_col = lerp(room, "", g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.10, 0.08, 0.06, 1)), "", curtain_w, "")
    shown = lerp(wetted, "", room_col, "", glass, "")
    glass_rough = g.node(unreal.MaterialExpressionConstant, r=GLASS_ROUGHNESS)
    rough = lerp(rough, "", glass_rough, "", glass, "")
    metal = lerp(orm, "B", zero_s, "", glass, "")
    mel.connect_material_property(shown, "", unreal.MaterialProperty.MP_BASE_COLOR)
    flat = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0, 0, 1, 1))
    pane_normal = lerp(normal, "RGB", flat, "", glass, "")     # a pane is flat: the shared normal map made the reflections sparkle
    mel.connect_material_property(pane_normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)
    return mat


def build_instance(master, bid, set_name, shared, ageing, ageing2):
    mi = new_asset(f"{ROOT}/Materials", f"MI_B_{bid}_{set_name}", unreal.MaterialInstanceConstant,
                   unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    for key, tex in (("BC", shared[set_name]["BC"]), ("N", shared[set_name]["N"]), ("ORM", shared[set_name]["ORM"]),
                     ("Ageing", ageing), ("Ageing2", ageing2)):
        mel.set_material_instance_texture_parameter_value(mi, key, tex)
    detail, tone_amount = ROOF_DETAIL.get(set_name, (0.0, 0.0))
    mel.set_material_instance_scalar_parameter_value(mi, "RoofDetail", detail)
    mel.set_material_instance_scalar_parameter_value(mi, "ToneAmount", tone_amount)
    mel.set_material_instance_scalar_parameter_value(mi, "GlassMix", 1.0 if set_name == "OpaqueGlazing" else 0.0)
    t = building_r20.REPAIR_TINT[set_name]
    mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(t[0], t[1], t[2], 1.0))
    mel.update_material_instance(mi)
    mi.modify(True)
    eal.save_loaded_asset(mi, False)
    return mi


def stripped(rel):
    out = os.path.join(STAGE, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(SOURCE, rel), "rb") as f:
        data = ruin_kit.strip_glb(f.read())
    with open(out, "wb") as f:
        f.write(data)
    return out


def mesh_path(bid):
    return f"{ROOT}/Meshes/SM_{bid}"


def check_size(bid, rel, mesh):
    with open(os.path.join(SOURCE, rel), "rb") as f:
        lo, hi = building_r20.glb_bounds(f.read())
    want = building_r20.sorted_extents(lo, hi)
    box = mesh.get_bounding_box()
    got = sorted([(box.max.x - box.min.x) / 100.0, (box.max.y - box.min.y) / 100.0, (box.max.z - box.min.z) / 100.0])
    for g, w in zip(got, want):
        if abs(g - w) > building_r20.SIZE_TOLERANCE_M:
            raise SystemExit(f"{bid}: imported size {got} differs from the file's {want}")
    log(f"{bid}: bounds min ({box.min.x:.0f}, {box.min.y:.0f}, {box.min.z:.0f}) max ({box.max.x:.0f}, "
        f"{box.max.y:.0f}, {box.max.z:.0f}) cm")


def set_slots(mesh, bid, instances):
    for slot, sm in enumerate(mesh.get_editor_property("static_materials")):
        name = str(sm.get_editor_property("material_slot_name"))
        if name not in instances:
            raise SystemExit(f"{bid}: material slot {name!r} is not one of the shared sets")
        mesh.set_material(slot, instances[name])


def set_windows(mesh, b):
    """The Window_ sockets garrisoned men stand at (#708), from the run's LOD0 file."""
    with open(os.path.join(SOURCE, b["lods"]["lod0"]["glb"]), "rb") as f:
        log(f"{b['id']}: {building_sockets.set_window_sockets(mesh, f.read())} window sockets")


def import_building(b, instances):
    bid = b["id"]
    path = mesh_path(bid)
    if eal.does_asset_exist(path) and not FORCE:
        mesh = unreal.load_asset(path)
        set_slots(mesh, bid, instances)
        set_windows(mesh, b)
        mesh.modify(True)
        eal.save_loaded_asset(mesh, False)
        return False
    staging = f"{ROOT}/Meshes/_in_{bid}"
    mesh = import_file(stripped(b["lods"]["lod0"]["glb"]), staging, f"SM_{bid}", unreal.StaticMesh)
    check_size(bid, b["lods"]["lod0"]["glb"], mesh)
    for lod in (1, 2):
        if mesh_tools.import_lod(mesh, lod, stripped(b["lods"][f"lod{lod}"]["glb"])) != lod:
            raise SystemExit(f"{bid}: LOD {lod} was not imported")
    set_slots(mesh, bid, instances)
    set_windows(mesh, b)
    mesh_tools.remove_collisions(mesh)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", nanite)
    mesh.modify(True)
    eal.save_loaded_asset(mesh, False)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    here = str(mesh.get_path_name()).split(".")[0]
    if not eal.rename_asset(here, path):
        raise SystemExit(f"{bid}: could not move {here} to {path}")
    eal.delete_directory(staging)
    return True


def main():
    for name in ("B_Weather.png", "B_TileTone.png"):
        if not os.path.isfile(os.path.join(WEATHER_DIR, name)):
            raise SystemExit(f"{name} is not in {WEATHER_DIR}: run `python tools/unreal/building_weather.py <dir>` and set "
                             "CONTENTION_BUILDINGS_WEATHER to that folder")
    with open(os.path.join(SOURCE, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    problems = building_r20.check_manifest(manifest)
    if problems:
        raise SystemExit("run-20 manifest rejected: " + "; ".join(problems))
    missing = [f"{b['id']}_{kind}.png" for b in manifest["buildings"] for kind in ("Ageing", "Ageing2")
               if not os.path.isfile(os.path.join(AGE_DIR, f"{b['id']}_{kind}.png"))]
    if missing:
        raise SystemExit(f"{len(missing)} ageing masks missing from {AGE_DIR} (first: {missing[0]}): run "
                         "`python tools/unreal/building_age.py <run-20 folder> <dir>` and set CONTENTION_BUILDINGS_AGE to that folder")
    shared = {}
    for name, spec in manifest["shared_texture_sets"].items():
        files = spec["files"]
        shared[name] = {"BC": texture(files["base_color"], f"T_B_{name}_BC", "colour"),
                        "N": texture(files["normal"], f"T_B_{name}_N", "normal"),
                        "ORM": texture(files["orm"], f"T_B_{name}_ORM", "mask")}
    first = manifest["buildings"][0]["id"]
    weather_tex = {"WeatherTile": texture(os.path.join(WEATHER_DIR, "B_Weather.png"), "T_B_WeatherTile", "mask"),
                   "TileTone": texture(os.path.join(WEATHER_DIR, "B_TileTone.png"), "T_B_TileTone", "mask")}
    master = build_master({**shared["LimeRender"], **weather_tex, "Ageing": texture(manifest["buildings"][0]["ageing_mask"]["file"], f"T_B_{first}_Ageing", "ageing")})   # the run's own mask is only the parameter's default
    done = kept = 0
    for b in manifest["buildings"]:
        ageing = texture(os.path.join(AGE_DIR, f"{b['id']}_Ageing.png"), f"T_B_{b['id']}_Age", "ageing", FORCE_AGE)
        ageing2 = texture(os.path.join(AGE_DIR, f"{b['id']}_Ageing2.png"), f"T_B_{b['id']}_Age2", "ageing", FORCE_AGE)
        instances = {s: build_instance(master, b["id"], s, shared, ageing, ageing2) for s in building_r20.SETS}
        if import_building(b, instances):
            done += 1
        else:
            kept += 1
        log(f"{b['id']} ready ({done} imported, {kept} kept)")
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log(f"done: {done} meshes imported, {kept} already there; master and {len(manifest['buildings']) * len(building_r20.SETS)} instances rebuilt")


main()
