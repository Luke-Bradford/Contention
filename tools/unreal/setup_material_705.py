"""Layered material proof on village_house_2 and village_church (#705): run-21 texture sets with real height, a render-over-brick
master with Nanite displacement, wear that moves colour, roughness and normal together, a glass material with a stable
pane id, and section-depth kit pieces (plinth, lintels) added to the two meshes.

Run headless from the repo root, in the background (it imports 16 textures and two meshes with three LODs; a tool timeout
would kill the editor, review-lessons 21):
  set CONTENTION_R21_SETS=D:/Contention/work/assets-r21-materials/sets      (default)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/setup_material_705.py"

Reads the run-20 manifest and ageing masks that setup_buildings_r20.py used (CONTENTION_BUILDINGS_R20, _AGE, _WEATHER) and
writes under /Game/Environment/Buildings/ (Content/ is Perforce, never git; back it up before running):
  Textures/T_R21_<Set>_{BC,N,ORM,H}   the four run-21 sets: BC sRGB; N normal map, OpenGL, green flipped for Unreal; ORM linear;
                                      H the 16-bit height, linear, no sRGB
  Materials/M_BuildingL               the layered opaque master (Nanite tessellation + displacement)
  Materials/M_BuildingGlass           the opaque glazing master (pane id in vertex colour R)
  Materials/MI_L_<id>_<Set>           the layered instance of each run-21 set per building; the other slots keep their M_Building
                                      instances; the glazing slot gets MI_G_<id>
  Meshes/SM_<id>                      re-imported from the GLB with the kit (building_kit_705.py), LODs 1-2 from the original

The numbers below are the master's contract (also the PR's channel table): see the comments at each constant.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_kit_705  # noqa: E402
import building_r20  # noqa: E402
import level_rig  # noqa: E402
import ruin_kit  # noqa: E402

SETS_DIR = os.environ.get("CONTENTION_R21_SETS", "D:/Contention/work/assets-r21-materials/sets")
SOURCE = os.environ.get("CONTENTION_BUILDINGS_R20", "D:/Contention/work/assets-r20-map01-buildings")
STAGE = os.environ.get("CONTENTION_705_STAGE", "D:/Contention/work/705/glb")
ROOT = "/Game/Environment/Buildings"
BUILDINGS = ("village_house_2", "village_church")
# Set -> (run-20 UV0 repeat in metres, height range in mm as exported). The run-21 sets cover 4 m; UV0 is in units of the old repeat.
R21 = {"LimeRender": ((0.96, 0.96), 5.0), "FiredBrick": ((1.04, 1.2), 9.0), "ClayTile": ((1.368, 1.02), 22.0), "ProfileSheet": ((1.2, 1.2), 20.0)}
SET_M = 4.0
BRICK_SET = "FiredBrick"
COAT_MM = 9.0                 # the render stands this proud of the brick face where it is whole (a brick course is 65 mm)
DISP_MAX_MM = 25.0            # displacement 1.0 = this many mm (the material's displacement magnitude)
DIRT_COLOUR, MOSS_COLOUR, SOOT_COLOUR = (0.11, 0.10, 0.085), (0.047, 0.070, 0.025), (0.012, 0.011, 0.010)
DIRT_GAIN, MOSS_GAIN, REPAIR_GAIN = 1.7, 1.5, 0.9
SPLASH_CM = 90.0              # rising damp / splash zone height above the building's grade
DAMP_DARKEN, DAMP_ROUGHNESS, DIRT_ROUGHNESS, MOSS_ROUGHNESS, SOOT_ROUGHNESS = 0.22, 0.42, 0.88, 0.86, 0.72
MACRO_AMOUNT = 0.08           # base colour x (1 +- 0.08) from two scales (about 11 m and 3.4 m) of the weathering texture, seeded per building
DETAIL_TILE, DETAIL_STRENGTH = 6.1, 0.35
WEATHER_REPEAT_M = building_r20.WEATHER_REPEAT_M
ROOF_DETAIL = {"ClayTile": 0.8, "ProfileSheet": 0.5}
CAVITY_DARK = {"LimeRender": 0.10, "FiredBrick": 0.35, "ClayTile": 0.45, "ProfileSheet": 0.30}   # how much darker the lowest part of each set's relief is
ROOF_DARKEN, ROOF_MOSS_GAIN = 0.30, 0.65
GLASS_DARK = (0.006, 0.07)    # linear luminance of a dark room behind a pane, per pane id
GLASS_ROUGH_CLEAN, GLASS_ROUGH_GRIME = 0.07, 0.24
WEATHER_DIR = os.environ.get("CONTENTION_BUILDINGS_WEATHER", "D:/Contention/work/692/tex")
AGE_DIR = os.environ.get("CONTENTION_BUILDINGS_AGE", "D:/Contention/work/695/masks")

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)   # get_editor_subsystem returns None in the commandlet
SAMPLERS = unreal.MaterialSamplerType
TS = unreal.MaterialExpressionTextureSampleParameter2D


def log(text):
    unreal.log(f"CONTENTION material705: {text}")


def import_file(path, folder, name, cls):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, cls)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} {cls.__name__} assets, expected 1")
    return found[0]


def texture(path, name, kind):
    if eal.does_asset_exist(f"{ROOT}/Textures/{name}") and os.environ.get("CONTENTION_705_FORCE", "0") != "1":
        return unreal.load_asset(f"{ROOT}/Textures/{name}")
    tex = import_file(path, f"{ROOT}/Textures", name, unreal.Texture2D)
    C = unreal.TextureCompressionSettings
    if kind == "colour":
        level_rig.setp(tex, compression_settings=C.TC_DEFAULT, srgb=True)
    elif kind == "normal":
        level_rig.setp(tex, compression_settings=C.TC_NORMALMAP, srgb=False, flip_green_channel=True)    # OpenGL +Y green -> Unreal
    elif kind == "height":
        level_rig.setp(tex, compression_settings=C.TC_GRAYSCALE, srgb=False)
    elif kind == "ageing":
        level_rig.setp(tex, compression_settings=C.TC_MASKS, srgb=False, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    else:
        level_rig.setp(tex, compression_settings=C.TC_MASKS, srgb=False)
    tex.modify(True)
    eal.save_loaded_asset(tex, False)
    return tex


def existing(name):
    path = f"{ROOT}/Textures/{name}"
    return unreal.load_asset(path) if eal.does_asset_exist(path) else None


class Graph:
    def __init__(self, mat):
        self.mat, self.y = mat, 0

    def node(self, cls, x=-600, **props):
        e = mel.create_material_expression(self.mat, cls, x, self.y)
        self.y += 120
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.mat.get_name()}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    # small builders; a value is a (node, output) pair
    def c(self, v):
        return (self.node(unreal.MaterialExpressionConstant, r=float(v)), "")

    def c3(self, rgb):
        return (self.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*rgb, 1)), "")

    def p(self, name, v):
        return (self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(v)), "")

    def op(self, cls, **ins):
        n = self.node(cls)
        for k, v in ins.items():
            if isinstance(v, tuple):
                self.link(v[0], v[1], n, k)
        return (n, "")

    def mul(self, a, b):
        if not isinstance(b, tuple):
            n = self.node(unreal.MaterialExpressionMultiply, const_b=float(b))
            self.link(a[0], a[1], n, "A")
            return (n, "")
        return self.op(unreal.MaterialExpressionMultiply, A=a, B=b)

    def add(self, a, b):
        if not isinstance(b, tuple):
            n = self.node(unreal.MaterialExpressionAdd, const_b=float(b))
            self.link(a[0], a[1], n, "A")
            return (n, "")
        return self.op(unreal.MaterialExpressionAdd, A=a, B=b)

    def sub(self, a, b):
        if not isinstance(b, tuple):
            n = self.node(unreal.MaterialExpressionSubtract, const_b=float(b))
            self.link(a[0], a[1], n, "A")
            return (n, "")
        return self.op(unreal.MaterialExpressionSubtract, A=a, B=b)

    def lerp(self, a, b, t):
        return self.op(unreal.MaterialExpressionLinearInterpolate, A=a, B=b, Alpha=t)

    def sat(self, a):
        return self._unary(unreal.MaterialExpressionSaturate, a)

    def _unary(self, cls, a):
        n = self.node(cls)
        self.link(a[0], a[1], n, "")
        return (n, "")

    def one_minus(self, a):
        return self._unary(unreal.MaterialExpressionOneMinus, a)

    def mask(self, a, chan):
        n = self.node(unreal.MaterialExpressionComponentMask, r=chan == "r", g=chan == "g", b=chan == "b", a=chan == "a")
        self.link(a[0], a[1], n, "")
        return (n, "")

    def mask2(self, a, chans):
        n = self.node(unreal.MaterialExpressionComponentMask, r="r" in chans, g="g" in chans, b="b" in chans, a=False)
        self.link(a[0], a[1], n, "")
        return (n, "")

    def tex(self, name, sampler, default, uv=None):
        n = self.node(TS, parameter_name=name, sampler_type=sampler, texture=default)
        if uv is not None:
            self.link(uv[0], uv[1], n, "UVs")
        return n

    def append2(self, a, b):
        return self.op(unreal.MaterialExpressionAppendVector, A=a, B=b)


def new_asset(folder, name, cls, factory):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, folder, cls, factory)


def build_collection():
    """MPC_Look705: one vector, CoatLoss = (world x, y, z in cm, radius in cm). Look-dev only: radius 0 (the default) is off, and a
    render coat within the radius of the point is treated as lost, so the brick under it shows with its own colour, relief and
    roughness. `Contention.CoatLoss <x> <y> <z> <r>` sets it (metres, sim frame)."""
    path = f"{ROOT}/Materials/MPC_Look705"
    # A re-run keeps the asset (the master references it, so it cannot be deleted while loaded) and rewrites its one parameter.
    mpc = unreal.load_asset(path) if eal.does_asset_exist(path) else assets.create_asset(
        "MPC_Look705", f"{ROOT}/Materials", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    if mpc is None:
        raise SystemExit(f"cannot create or load {path}")
    param = unreal.CollectionVectorParameter()
    param.set_editor_property("parameter_name", "CoatLoss")
    param.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    mpc.set_editor_property("vector_parameters", [param])
    mpc.modify(True)
    eal.save_loaded_asset(mpc, False)
    return mpc


def build_master(d, collection):
    """M_BuildingL. Channel contract (also in the PR):
      UV0 x UVScale -> BC (sRGB), N (OpenGL, flipped on import), ORM (R AO, G roughness, B metallic), H (16-bit height, linear)
      UV1 -> Ageing (R dirt and runoff, G moss, B repairs) and Ageing2 (R coat off, G faded, B soot): the building's own masks
      world XY/XZ/YZ -> WeatherTile (R broad stain, G moss patches, B fine grain), 8 m repeat; macro variation reads R at 11 m and 3.4 m
      Layered = 1 (render slots): render over brick, height-blended by the coat-off mask; brick relief and colour show where it is lost."""
    mat = new_asset(f"{ROOT}/Materials", "M_BuildingL", unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, used_with_nanite=True, used_with_instanced_static_meshes=True, enable_tessellation=True)
    g = Graph(mat)
    # --- UVs
    uv0 = (g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0), "")
    uv1 = (g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1), "")
    uv_scale = (g.node(unreal.MaterialExpressionVectorParameter, parameter_name="UVScale", default_value=unreal.LinearColor(0.24, 0.24, 0, 0)), "")
    uvs = g.mul(uv0, g.mask2(uv_scale, "rg"))
    # --- run-21 samples (primary set and the brick under a render coat)
    base = g.tex("BC", SAMPLERS.SAMPLERTYPE_COLOR, d["BC"], uvs)
    nrm = g.tex("N", SAMPLERS.SAMPLERTYPE_NORMAL, d["N"], uvs)
    orm = g.tex("ORM", SAMPLERS.SAMPLERTYPE_MASKS, d["ORM"], uvs)
    hgt = g.tex("H", SAMPLERS.SAMPLERTYPE_MASKS, d["H"], uvs)
    bbase = g.tex("BrickBC", SAMPLERS.SAMPLERTYPE_COLOR, d["BrickBC"], uvs)
    bnrm = g.tex("BrickN", SAMPLERS.SAMPLERTYPE_NORMAL, d["BrickN"], uvs)
    borm = g.tex("BrickORM", SAMPLERS.SAMPLERTYPE_MASKS, d["BrickORM"], uvs)
    bhgt = g.tex("BrickH", SAMPLERS.SAMPLERTYPE_MASKS, d["BrickH"], uvs)
    ageing = g.tex("Ageing", SAMPLERS.SAMPLERTYPE_MASKS, d["Ageing"], uv1)
    ageing2 = g.tex("Ageing2", SAMPLERS.SAMPLERTYPE_MASKS, d["Ageing"], uv1)
    R = lambda n: (n, "R")
    G_ = lambda n: (n, "G")
    B_ = lambda n: (n, "B")
    layered = g.p("Layered", 0.0)
    roof = g.p("RoofDetail", 0.0)
    wet = g.p("Wetness", 0.0)
    seed = g.p("Seed", 0.0)
    height_mm = g.p("HeightMm", 5.0)
    # --- world-space weathering (8 m repeat): walls from three sides by the normal, roofs in plan
    world = (g.node(unreal.MaterialExpressionWorldPosition), "")
    obj = (g.node(unreal.MaterialExpressionObjectPositionWS), "")
    k = 1.0 / (WEATHER_REPEAT_M * 100.0)
    wxy = g.mul(g.mask2(world, "rg"), k)
    wyz = g.mul(g.mask2(world, "gb"), k)
    wxz = g.mul(g.mask2(world, "rb"), k)
    vn = (g.node(unreal.MaterialExpressionVertexNormalWS), "")
    nabs = g._unary(unreal.MaterialExpressionAbs, vn)
    npow = (g.node(unreal.MaterialExpressionPower, const_exponent=4.0), "")
    g.link(nabs[0], nabs[1], npow[0], "Base")
    nsum = g.op(unreal.MaterialExpressionDotProduct, A=npow, B=g.c3((1, 1, 1)))
    nw = g.op(unreal.MaterialExpressionDivide, A=npow, B=nsum)
    tri = None
    for uvn, chan in ((wyz, "r"), (wxz, "g"), (wxy, "b")):
        s = g.tex("Weather" + chan.upper(), SAMPLERS.SAMPLERTYPE_MASKS, d["WeatherTile"], uvn)
        term = g.mul((s, "RGB"), g.mask(nw, chan))
        tri = term if tri is None else g.add(tri, term)
    roof_s = g.tex("WeatherRoof", SAMPLERS.SAMPLERTYPE_MASKS, d["WeatherTile"], wxy)
    roof_flag = g.sat(g.mul(roof, 10.0))
    wd = g.lerp(tri, (roof_s, "RGB"), roof_flag)
    wd_r, wd_g, wd_b = g.mask(wd, "r"), g.mask(wd, "g"), g.mask(wd, "b")
    # --- macro variation, 11 m and 3.4 m, offset by the building's seed
    seed_off = g.mul(seed, 1.0)
    uv_m1 = g.add(g.mul(g.mask2(world, "rg"), k * 0.72), g.append2(seed_off, g.mul(seed, 0.61)))
    uv_m2 = g.add(g.mul(g.mask2(world, "rg"), k * 2.35), g.append2(g.mul(seed, 0.37), seed_off))
    m1 = g.tex("WeatherMacroA", SAMPLERS.SAMPLERTYPE_MASKS, d["WeatherTile"], uv_m1)
    m2 = g.tex("WeatherMacroB", SAMPLERS.SAMPLERTYPE_MASKS, d["WeatherTile"], uv_m2)
    macro_v = g.add(g.mul(R(m1), 0.6), g.mul(R(m2), 0.4))
    macro = g.add(g.mul(g.sub(macro_v, 0.5), 2.0 * MACRO_AMOUNT), 1.0)
    # --- layer weight: 1 where the render coat holds, 0 where it is lost (the brick shows). Lost first in the render's thin spots.
    edge = g.add(g.mul(wd_r, 0.9), 0.55)
    bare0 = g.sat(g.mul(g.sub(R(ageing2), g.mul(g.one_minus(wd_r), 0.5)), 2.5))
    # look-dev coat loss (MPC_Look705.CoatLoss): inside the radius the coat is gone, its edge broken up by the weathering's stain channel
    loss = (g.node(unreal.MaterialExpressionCollectionParameter, collection=collection, parameter_name="CoatLoss"), "")
    loss_d = g.op(unreal.MaterialExpressionDistance, A=g.mask2(world, "rgb"), B=g.mask2(loss, "rgb"))
    loss_r = g.mask(loss, "a")
    loss_w = g.sat(g.mul(g.sub(g.add(g.sub(loss_r, loss_d), g.mul(g.sub(wd_r, 0.5), g.mul(loss_r, 0.5))), 0.0), 0.04))
    bare = g.add(bare0, g.mul(g.sub(g.c(1.0), bare0), loss_w))
    w_hold = g.sat(g.mul(g.sub(g.add(R(hgt), g.mul(g.one_minus(bare), 2.0)), 1.0), 10.0))
    w = g.lerp(g.c(1.0), w_hold, layered)
    # --- masks (all from the building's own geometry or the world weathering)
    dirt_wall = g.sat(g.mul(g.mul(R(ageing), DIRT_GAIN), edge))
    dirt = g.lerp(dirt_wall, g.c(0.0), roof_flag)
    moss_wall = g.sat(g.mul(g.mul(G_(ageing), MOSS_GAIN), edge))
    moss_roof = g.sat(g.mul(g.mul(G_(ageing), g.add(g.mul(wd_g, 1.4), 0.45)), ROOF_MOSS_GAIN))
    moss = g.lerp(moss_wall, moss_roof, roof_flag)
    soot = g.sat(g.mul(g.mul(B_(ageing2), 0.95), g.add(g.mul(wd_r, 0.6), 0.5)))
    faded = g.mul(G_(ageing2), 0.7)
    zl = g.sub(g.mask(world, "b"), g.mask(obj, "b"))                      # cm above the building's grade (pivot at grade)
    splash = g.sat(g.sub(g.c(1.0), g.mul(zl, 1.0 / SPLASH_CM)))
    damp_raw = g.add(g.mul(splash, g.add(g.mul(wd_r, 0.5), 0.55)), g.mul(g.mul(wet, R(ageing)), 1.0))
    damp = g.mul(g.sat(damp_raw), g.one_minus(roof_flag))
    # --- colour
    prim_col = g.mul(g.mul((base, "RGB"), macro), (g.node(unreal.MaterialExpressionVertexColor), ""))
    stain = g.one_minus(g.mul(g.mul(wd_r, roof_flag), ROOF_DARKEN))
    grain = g.add(g.mul(wd_b, 0.2), 0.9)
    grain_mix = g.lerp(g.c(1.0), grain, roof)
    prim_col = g.mul(g.mul(prim_col, stain), grain_mix)
    brick_col = g.mul((bbase, "RGB"), macro)
    col = g.lerp(brick_col, prim_col, w)
    tint = (g.node(unreal.MaterialExpressionVectorParameter, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1)), "")
    repair = g.lerp(g.c3((1, 1, 1)), tint, g.mul(g.mul(B_(ageing), REPAIR_GAIN), w))
    col = g.mul(col, repair)
    col = g.lerp(col, g.mul(g.add(g.mul(col, 1.22), 0.02), 1.0), faded)    # faded patches chalk up
    col = g.lerp(col, g.c3(DIRT_COLOUR), dirt)
    col = g.lerp(col, g.c3(MOSS_COLOUR), moss)
    col = g.lerp(col, g.c3(SOOT_COLOUR), soot)
    col = g.mul(col, g.one_minus(g.mul(damp, DAMP_DARKEN)))                # damp darkens; it is not dirt
    # Cavity from the height, computed here and not stored in the source colour (which stays free of baked light): the low parts of the
    # relief (the overlap under a tile lip, a rib's valley, a joint) are darker at the pixel scale the shadow maps cannot reach. Per-set strength.
    cav_h = g.lerp(R(bhgt), R(hgt), w)
    col = g.mul(col, g.lerp(g.sub(g.c(1.0), g.p("CavityDark", 0.0)), g.c(1.0), g.sat(g.mul(cav_h, 1.8))))
    # --- roughness: from the layers, then every wear mask moves it
    rough = g.lerp((borm, "G"), (orm, "G"), w)
    rough = g.lerp(rough, g.c(DIRT_ROUGHNESS), g.mul(dirt, 0.6))
    rough = g.lerp(rough, g.c(MOSS_ROUGHNESS), moss)
    rough = g.add(rough, g.mul(faded, 0.08))
    rough = g.lerp(rough, g.c(SOOT_ROUGHNESS), soot)
    rough = g.lerp(rough, g.c(DAMP_ROUGHNESS), g.mul(g.mul(damp, 0.7), g.one_minus(moss)))
    rough = g.sat(rough)
    # --- normal: layers, flattened under dirt/moss, a detail sample on top
    n0 = g.lerp((bnrm, "RGB"), (nrm, "RGB"), w)
    flat = g.c3((0, 0, 1))
    n1 = g.lerp(n0, flat, g.sat(g.add(g.mul(dirt, 0.4), g.mul(moss, 0.6))))
    det_uv = g.mul(uvs, DETAIL_TILE)
    det = g.tex("N", SAMPLERS.SAMPLERTYPE_NORMAL, d["N"], det_uv)
    det_xy = g.mul(g.mask2((det, "RGB"), "rg"), g.mul(g.p("DetailStrength", DETAIL_STRENGTH), 1.0))
    n_xy = g.add(g.mask2(n1, "rg"), det_xy)
    n2 = g.op(unreal.MaterialExpressionNormalize, VectorInput=g.append2(n_xy, g.mask(n1, "b")))
    # --- relief (mm): the render stands COAT_MM above the brick face; moss adds a thin cushion
    brick_mm = g.mul(R(bhgt), float(R21[BRICK_SET][1]))
    render_mm = g.add(g.mul(R(hgt), height_mm), COAT_MM)
    layered_mm = g.lerp(brick_mm, render_mm, w)
    plain_mm = g.mul(R(hgt), height_mm)
    relief_mm = g.add(g.lerp(plain_mm, layered_mm, layered), g.mul(moss, 2.0))
    disp = g.sat(g.mul(relief_mm, 1.0 / DISP_MAX_MM))
    # --- AO and metallic
    ao = g.lerp((borm, "R"), (orm, "R"), w)
    metal = g.lerp(g.c(0.0), (orm, "B"), w)
    # Displacement is a hidden material output (not in Python's EMaterialProperty), so the graph ends in a Make Material
    # Attributes node, whose "Displacement" pin is reachable by name.
    level_rig.setp(mat, use_material_attributes=True)
    make = g.node(unreal.MaterialExpressionMakeMaterialAttributes, x=0)
    for (node, out), pin in ((col, "BaseColor"), (n2, "Normal"), (ao, "AmbientOcclusion"), (rough, "Roughness"), (metal, "Metallic"), (disp, "Displacement")):
        g.link(node, out, make, pin)
    mel.connect_material_property(make, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    level_rig.setp(mat, displacement_scaling=unreal.DisplacementScaling(magnitude=DISP_MAX_MM / 10.0, center=0.0))
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)
    return mat


def build_glass(d):
    """M_BuildingGlass: opaque, a dark room behind the pane (its brightness from the pane id in COLOR_0.r), a smooth pane whose
    roughness comes from the grime (ageing R at the pane's chart), flat normal, the sky and street in its reflections."""
    mat = new_asset(f"{ROOT}/Materials", "M_BuildingGlass", unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, used_with_nanite=True, used_with_instanced_static_meshes=True)
    g = Graph(mat)
    vid = g.mask((g.node(unreal.MaterialExpressionVertexColor), ""), "r")
    h1 = g._unary(unreal.MaterialExpressionFrac, g.mul(vid, 17.0))
    h2 = g._unary(unreal.MaterialExpressionFrac, g.mul(vid, 131.0))
    lo, hi = GLASS_DARK
    room = g.add(g.mul(g.mul(h1, h1), hi - lo), lo)
    curtain = g.sat(g.mul(g.sub(h2, 0.82), 25.0))
    lit = g.c3((0.10, 0.08, 0.06))
    col = g.lerp(g.mul(g.c3((0.6, 0.75, 1.0)), room), lit, g.mul(curtain, 0.8))
    grime = g.sat(g.add(g.mul(h2, 0.5), 0.2))
    rough = g.lerp(g.c(GLASS_ROUGH_CLEAN), g.c(GLASS_ROUGH_GRIME), grime)
    mel.connect_material_property(col[0], col[1], unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough[0], rough[1], unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(g.c(0.0)[0], "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(g.c(0.5)[0], "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)
    return mat


def stripped(rel, kit=None):
    out = os.path.join(STAGE, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(SOURCE, rel), "rb") as f:
        data = f.read()
    if kit:
        data, report = building_kit_705.kit_glb(data, *kit)
        log(f"{rel}: kit {report}")
    with open(out, "wb") as f:
        f.write(ruin_kit.strip_glb(data))
    return out


def check_inputs(manifest):
    """Every input and every kit, before the first asset is touched (review-lessons 11): a bad file stops the run with the level's
    Content as it was. Returns {building id: (staged LOD0, LOD1, LOD2 file paths)}; LOD0 carries the kit."""
    by_id = {b["id"]: b for b in manifest["buildings"]}
    missing = [bid for bid in BUILDINGS if bid not in by_id]
    if missing:
        raise SystemExit(f"the run-20 manifest has no {missing}")
    for name in R21:
        for f in ("BC.png", "N.png", "ORM.png", "Height.png"):
            if not os.path.isfile(os.path.join(SETS_DIR, name, f)):
                raise SystemExit(f"{os.path.join(SETS_DIR, name, f)} is missing (CONTENTION_R21_SETS)")
    for rel in ("T_B_WeatherTile",):
        if not eal.does_asset_exist(f"{ROOT}/Textures/{rel}"):
            raise SystemExit(f"{ROOT}/Textures/{rel} is missing: run setup_buildings_r20.py first")
    staged = {}
    for bid in BUILDINGS:
        b = by_id[bid]
        for kind in ("Age", "Age2"):
            if not eal.does_asset_exist(f"{ROOT}/Textures/T_B_{bid}_{kind}"):
                raise SystemExit(f"{ROOT}/Textures/T_B_{bid}_{kind} is missing: run setup_buildings_r20.py first")
        if not eal.does_asset_exist(f"{ROOT}/Meshes/SM_{bid}"):
            raise SystemExit(f"{ROOT}/Meshes/SM_{bid} is missing: run setup_buildings_r20.py first (this script replaces it)")
        doors = [(e["opening_center_map_m"][0], e["opening_center_map_m"][1], e["aperture_width_m"]) for e in b["entrances"] if e["kind"] == "door"]
        kit = (b["footprint_map_m"], b["centroid_map_m"], doors)
        staged[bid] = (stripped(b["lods"]["lod0"]["glb"], kit), stripped(b["lods"]["lod1"]["glb"]), stripped(b["lods"]["lod2"]["glb"]))
    return staged


def main():
    with open(os.path.join(SOURCE, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    by_id = {b["id"]: b for b in manifest["buildings"]}
    staged = check_inputs(manifest)
    tex = {}
    for name in R21:
        folder = os.path.join(SETS_DIR, name)
        tex[name] = {"BC": texture(os.path.join(folder, "BC.png"), f"T_R21_{name}_BC", "colour"),
                     "N": texture(os.path.join(folder, "N.png"), f"T_R21_{name}_N", "normal"),
                     "ORM": texture(os.path.join(folder, "ORM.png"), f"T_R21_{name}_ORM", "mask"),
                     "H": texture(os.path.join(folder, "Height.png"), f"T_R21_{name}_H", "height")}
        log(f"{name} textures in")
    brick = tex[BRICK_SET]
    weather = existing("T_B_WeatherTile")
    ageing_default = existing(f"T_B_{BUILDINGS[0]}_Age")
    master = build_master({"BC": tex["LimeRender"]["BC"], "N": tex["LimeRender"]["N"], "ORM": tex["LimeRender"]["ORM"], "H": tex["LimeRender"]["H"],
                           "BrickBC": brick["BC"], "BrickN": brick["N"], "BrickORM": brick["ORM"], "BrickH": brick["H"],
                           "Ageing": ageing_default, "WeatherTile": weather}, build_collection())
    glass = build_glass({})
    for bid in BUILDINGS:
        b = by_id[bid]
        ageing, ageing2 = existing(f"T_B_{bid}_Age"), existing(f"T_B_{bid}_Age2")
        seed = (b.get("seed", 0) % 997) / 997.0
        instances = {}
        for set_name, ((ru, rv), hmm) in R21.items():
            mi = new_asset(f"{ROOT}/Materials", f"MI_L_{bid}_{set_name}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mi.set_editor_property("parent", master)
            for key, t in (("BC", tex[set_name]["BC"]), ("N", tex[set_name]["N"]), ("ORM", tex[set_name]["ORM"]), ("H", tex[set_name]["H"]),
                           ("Ageing", ageing), ("Ageing2", ageing2)):
                mel.set_material_instance_texture_parameter_value(mi, key, t)
            mel.set_material_instance_vector_parameter_value(mi, "UVScale", unreal.LinearColor(ru / SET_M, rv / SET_M, 0, 0))
            mel.set_material_instance_scalar_parameter_value(mi, "HeightMm", hmm)
            mel.set_material_instance_scalar_parameter_value(mi, "Layered", 1.0 if set_name == "LimeRender" else 0.0)
            mel.set_material_instance_scalar_parameter_value(mi, "RoofDetail", ROOF_DETAIL.get(set_name, 0.0))
            mel.set_material_instance_scalar_parameter_value(mi, "Seed", seed)
            mel.set_material_instance_scalar_parameter_value(mi, "CavityDark", CAVITY_DARK[set_name])
            t = building_r20.REPAIR_TINT[set_name]
            mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(t[0], t[1], t[2], 1.0))
            mel.update_material_instance(mi)
            mi.modify(True)
            eal.save_loaded_asset(mi, False)
            instances[set_name] = mi
        gi = new_asset(f"{ROOT}/Materials", f"MI_G_{bid}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        gi.set_editor_property("parent", glass)
        mel.update_material_instance(gi)
        eal.save_loaded_asset(gi, False)
        instances["OpaqueGlazing"] = gi
        # mesh: the kit on LOD0, LODs 1-2 as imported by run 20 (all staged and checked before the run's first import)
        path = f"{ROOT}/Meshes/SM_{bid}"
        staging = f"{ROOT}/Meshes/_in_{bid}"
        mesh = import_file(staged[bid][0], staging, f"SM_{bid}", unreal.StaticMesh)
        for lod in (1, 2):
            if mesh_tools.import_lod(mesh, lod, staged[bid][lod]) != lod:
                raise SystemExit(f"{bid}: LOD {lod} was not imported")
        old = unreal.load_asset(path)
        old_slots = {str(sm.get_editor_property("material_slot_name")): old.get_material(i) for i, sm in enumerate(old.get_editor_property("static_materials"))}
        for slot, sm in enumerate(mesh.get_editor_property("static_materials")):
            name = str(sm.get_editor_property("material_slot_name"))
            mesh.set_material(slot, instances[name] if name in instances else old_slots[name])
        mesh_tools.remove_collisions(mesh)
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", True)
        mesh.set_editor_property("nanite_settings", nanite)
        mesh.modify(True)
        eal.save_loaded_asset(mesh, False)
        eal.delete_asset(path)
        if not eal.rename_asset(str(mesh.get_path_name()).split(".")[0], path):
            raise SystemExit(f"{bid}: could not move the new mesh to {path}")
        eal.delete_directory(staging)
        log(f"{bid} done: {len(mesh.get_editor_property('static_materials'))} slots")
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log("done")


main()
