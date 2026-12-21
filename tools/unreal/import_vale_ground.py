"""Brodek Vale's battle ground (#934): Codex's unique ground maps under the battle's own material.

Run headless from the worktree root, under the editor lock (Saved/Court/Editor.lock):
  set CONTENTION_VALE_GROUND=<main checkout>/Saved/Court/Furrow916Kit  (ground.json and its two PNGs; the default, found from git)
  set CONTENTION_CC0=D:/Contention/tools/cc0/ambientcg
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/import_vale_ground.py"

The default delivery is Codex's Furrow kit (tools/art/court/FURROW.md), promoted by the #1234 trial over the earlier Organic one
(GROUND.md, still imported as the variant Organic for A/B runs). Brodek Vale's moisture.bin is still Organic's
(import_vale_moisture.py's own default): the trial changed the ground maps only.

Checks first (tools/art/court/GROUND.md): each PNG's SHA-256 against ground.json, ground.json's map_sha256 against the
map the game loads (data/maps/brodek_vale/map.json, in the LF or the CRLF form, as the art study records), and for a delivery with
a release record in the repo (RELEASES) ground.json against that record. Then imports
  /Game/Environment/Vale/T_ValeGround_Albedo      4096 square, sRGB, 0.25 m a pixel
  /Game/Environment/Vale/T_ValeGround_Substrate   4096 square, linear: R roughness, G exposed soil, B moisture
  /Game/Environment/Vale/M_ValeGround             AContentionMapView::BuildTerrain draws the Vale ground with it
The first pixel is the south-west corner and rows run north, so v = y / 1024 in sim metres (world Y is -y, hence the sign).

#1188 adds the turnouts' traffic pass (ContentionPasture, AContentionMapView::ValeGroundWithTraffic): a map-wide mask set at run
time as the texture parameter ValeTraffic (R distance to the nearest wheel path's centre over TRAFFIC_REACH_M, G its wear,
B broken turf beside the turns), TrafficMapM its side in metres, TrafficOn 0 or 1 (default 0: with it off the material draws
exactly what it drew before). A wheel path is the soil and mud scans darkened by RutTint, wetter (shinier) where the ground is
wet; broken turf is the soil scan lightened by ApronTint. The default ValeTraffic is a 4 x 4 "far from any path" texture,
T_ValeTraffic_Default, written here. The material is rebuilt in place: delete_asset is a force delete that nulls every reader, so an existing M_ValeGround keeps its package.

#1234 (ground trials): the two maps are texture parameters, ValeAlbedo and ValeSubstrate, whose defaults are the imported maps, so a
map view can draw another delivery through the same material (AContentionMapView::SetValeGroundVariant, -ContentionValeGround=<tag>,
Contention.ValeGround <tag>). With CONTENTION_VALE_GROUND_VARIANT=<tag> (letters and digits) this script only verifies the delivery
and imports its two maps as T_ValeGround_Albedo_<tag> and T_ValeGround_Substrate_<tag>, with the same settings; the material, the
scans and the default maps are left as they are:
  set CONTENTION_VALE_GROUND=D:/Repos/Contention/Saved/Court/Furrow916Kit
  set CONTENTION_VALE_GROUND_VARIANT=Furrow
#1283 trials Codex's Fallow kit (tools/art/court/FALLOW.md) the same way, as the variant Fallow
(CONTENTION_VALE_GROUND=<main checkout>/Saved/Court/Fallow916Kit, CONTENTION_VALE_GROUND_VARIANT=Fallow); Furrow stays the default.
Fallow is Codex's Silt maps (wet wheel tracks on the lanes) with the idle strips 3, 7, 11, 16 and 20 redrawn, so against Furrow
both differ. Captures: tools/unreal/run_vale_fallow_shots.ps1.

#1235: the material ends with Codex's track pass (tools/art/court/tread_material.py connect(), TREAD.md 4): TreadMask, TreadArea and
TreadAmount, set at run time by the battle view's track layer (ContentionTread). TreadAmount defaults to 0, which draws the ground
exactly as without the pass.

#1309: beyond the map's edges (the terrain skirt) the two maps are read blurred, more the further out, and the wheel paths fade out
within 8 m, so the clamped edge texels no longer draw straight streaks out to the horizon. Inside the map nothing changes.

M_ValeGround: base colour is the unique albedo; the three CC0 scans (Grass004 meadow, Ground109 soil, Ground112 mud;
GROUND.md) add the fine grain as a ratio to their own mean colour (a read of the scan's smallest mip), so they change the
texture of the ground and leave Codex's colour alone. Soil is mixed over grass by the substrate's green and mud over both by
its blue. Each scan is read twice, at two scales, one turned 31 degrees, and both reads are shifted by a slow warp read from
a large-scale mask, so the repeat length (3.4-4.7 m) draws no grid. At distance the mips fade the ratio to 1. Roughness is the
substrate's red channel (lower in wheel hollows and puddles); the scans' normals are blended the same way.
"""
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vale_ground_rules  # noqa: E402

REPO = Path(os.environ.get("CONTENTION_REPO", Path(__file__).resolve().parents[2]))
DELIVERY = "Furrow916Kit"  # #1234: the default delivery, in the main checkout's Saved/Court (was "Organic")
# Deliveries whose ground.json the repo records (folder name -> record, from the repo root).
RELEASES = {
    "Furrow916Kit": "tools/art/court/furrow_release.json",
    "Fallow916Kit": "tools/art/court/fallow_release.json",
}
VARIANT = os.environ.get("CONTENTION_VALE_GROUND_VARIANT", "")
CC0 = Path(os.environ.get("CONTENTION_CC0", "D:/Contention/tools/cc0/ambientcg"))
MAP = REPO / "data/maps/brodek_vale/map.json"
FOLDER = "/Game/Environment/Vale"
MAP_M = vale_ground_rules.MAP_M  # 1024: the maps' side in metres

# (set, tile m, turned read's tile m): the long repeats are from GROUND.md; the second read is a different, unrelated scale.
SETS = {"grass": ("Grass004", 3.8, 1.63), "soil": ("Ground109", 4.7, 2.03), "mud": ("Ground112", 3.37, 1.43)}
TURN_DEG = 31.0
WARP_SET, WARP_TILE_M, WARP_M = "Ground109", 41.0, 1.7   # the slow warp: a displacement scan read at 41 m, +-1.7 m
DETAIL = 0.9          # share of the scan's own contrast kept in the ratio (1 = all of it)
NORMAL_NEAR = 0.7     # scan normal strength
SPECULAR = 0.35       # as M_Terrain
# #1188 traffic pass. TRAFFIC_REACH_M is ContentionPasture::MaskReachM (Contention.Pasture.MaterialTable reads both).
TRAFFIC_REACH_M = 2.0
RUT_FULL_M, RUT_ZERO_M = 0.13, 0.28   # a wheel path is full within 0.13 m of its centre, gone at 0.28 (RutHalfM is 0.24)
RUT_TINT = (0.62, 0.56, 0.50)         # multiplies the ground's colour in a worn wheel path
APRON_TINT = (1.08, 1.03, 0.96)       # and beside the turns, by APRON_SHARE of the broken-turf mask
APRON_SHARE = 0.55
APRON_SOIL = 0.7                      # the soil scan's share in broken turf
RUT_WET_ROUGH = 0.78                  # a wet rut's roughness, times the ground's

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
CLAMP = unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS


def sha(path_or_bytes):
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return hashlib.sha256(data).hexdigest()


def delivery():
    """The art delivery folder: CONTENTION_VALE_GROUND, or Saved/Court/<DELIVERY> in the main checkout (git's common dir, so a
    lane worktree reads the shared one). Called from run(), not at import."""
    if os.environ.get("CONTENTION_VALE_GROUND"):
        return Path(os.environ["CONTENTION_VALE_GROUND"])
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=Path(__file__).resolve().parent,
                             capture_output=True, text=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise ValueError(f"cannot find the main checkout ({e}); set CONTENTION_VALE_GROUND") from e
    common = out.stdout.strip()
    folder = Path(common).parent / "Saved/Court" / DELIVERY if common and Path(common).is_absolute() else None
    if folder is None or not folder.is_dir():
        raise ValueError(f"git's common dir {common!r} gives no delivery folder {DELIVERY}; set CONTENTION_VALE_GROUND")
    return folder


def verify(src):
    info = json.loads((src / "ground.json").read_text(encoding="utf-8"))
    if src.name in RELEASES:
        record = json.loads((REPO / RELEASES[src.name]).read_text(encoding="utf-8"))
        vale_ground_rules.check_release(info, record, RELEASES[src.name])
    for key in ("albedo", "substrate"):
        if Path(info[key]["file"]).name != info[key]["file"]:
            raise ValueError(f"ground.json names {info[key]['file']!r}: a file name beside ground.json is expected")
        got = sha(src / info[key]["file"])
        if got != info[key]["sha256"]:
            raise ValueError(f"{info[key]['file']}: sha256 {got} does not match ground.json {info[key]['sha256']}")
    lf = MAP.read_bytes().replace(b"\r\n", b"\n")
    if info["map_sha256"] not in (sha(lf), sha(lf.replace(b"\n", b"\r\n"))):
        raise ValueError(f"ground.json map_sha256 {info['map_sha256']} is not the map {MAP}")
    if info["channels"] != ["roughness", "soil", "moisture"] or info["origin"] != "southwest" or info["pixels_per_m"] != 4:
        raise ValueError(f"unexpected ground.json layout: {info['channels']} {info['origin']} {info['pixels_per_m']}")
    print("CONTENTION vale ground: verified", info["albedo"]["sha256"][:12], info["substrate"]["sha256"][:12], "map", info["map_sha256"][:12])
    return info


def import_texture(path, name, kind):
    if not Path(path).is_file():
        raise ValueError(f"missing texture {path} (CONTENTION_CC0 = the ambientCG folder with the 2K-JPG sets)")
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = FOLDER
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = unreal.load_asset(f"{FOLDER}/{name}")
    if tex is None:
        raise ValueError(f"import of {path} failed")
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    elif kind == "colour":
        tex.set_editor_property("srgb", True)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    eal.save_loaded_asset(tex)
    return tex


class G:
    """MaterialEditingLibrary with the columns and the checked links the other material scripts use."""

    def __init__(self, mat):
        self.mat, self.row = mat, {}

    def node(self, cls, col, **props):
        y = self.row.get(col, 0)
        self.row[col] = y + 150
        e = mel.create_material_expression(self.mat, cls, -320 * col, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(self, a, out, b, pin):
        if not mel.connect_material_expressions(a, out, b, pin):
            raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{pin!r}")

    def op(self, cls, col, a, b, a_out="", b_out=""):
        e = self.node(cls, col)
        for v, out, pin, const in ((a, a_out, "A", "const_a"), (b, b_out, "B", "const_b")):
            if isinstance(v, (int, float)):
                e.set_editor_property(const, float(v))
            else:
                self.link(v, out, e, pin)
        return e

    def mul(self, col, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionMultiply, col, a, b, a_out, b_out)

    def add(self, col, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionAdd, col, a, b, a_out, b_out)

    def sub(self, col, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionSubtract, col, a, b, a_out, b_out)

    def div(self, col, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionDivide, col, a, b, a_out, b_out)

    def lerp(self, col, a, b, alpha, a_out="", b_out="", alpha_out=""):
        e = self.node(unreal.MaterialExpressionLinearInterpolate, col)
        for v, out, pin, const in ((a, a_out, "A", "const_a"), (b, b_out, "B", "const_b"), (alpha, alpha_out, "Alpha", "const_alpha")):
            if isinstance(v, (int, float)):
                e.set_editor_property(const, float(v))
            else:
                self.link(v, out, e, pin)
        return e

    def chan(self, col, src, c):
        """One channel of src as a float."""
        m = self.node(unreal.MaterialExpressionComponentMask, col, r=c == "R", g=c == "G", b=c == "B", a=c == "A")
        self.link(src, "", m, "")
        return m

    def vec(self, col, a, b):
        e = self.node(unreal.MaterialExpressionAppendVector, col)
        self.link(a, "", e, "A")
        self.link(b, "", e, "B")
        return e

    def const3(self, col, rgb):
        return self.node(unreal.MaterialExpressionConstant3Vector, col, constant=unreal.LinearColor(*rgb, 1.0))

    def tex(self, col, texture, uv, kind, source=WRAP, **extra):
        st = {"colour": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
              "mask": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind]
        s = self.node(unreal.MaterialExpressionTextureSample, col, texture=texture, sampler_type=st, sampler_source=source, **extra)
        self.link(uv, "", s, "UVs")
        return s


def traffic_default():
    """T_ValeTraffic_Default: 4 x 4 linear texels "far from any wheel path" (R 255), uncompressed, imported over itself."""
    tmp = Path(unreal.Paths.project_saved_dir()) / "vale_traffic_default.png"
    try:
        tmp.write_bytes(vale_ground_rules.tiny_png(4, 4, (255, 0, 0, 255)))
        task = unreal.AssetImportTask()
        task.filename = str(tmp)
        task.destination_path = FOLDER
        task.destination_name = "T_ValeTraffic_Default"
        task.automated = True
        task.replace_existing = True
        task.save = False
        tools.import_asset_tasks([task])
    finally:
        try:
            tmp.unlink(missing_ok=True)  # the import has read it; never left behind, also on failure
        except OSError:
            pass
    tex = unreal.load_asset(f"{FOLDER}/T_ValeTraffic_Default")
    if not isinstance(tex, unreal.Texture2D):
        raise ValueError(f"import of {tmp} failed")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.modify(True)
    eal.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def tread_pass():
    """Codex's tools/art/court/tread_material.py as he ships it, loaded from its own folder as a private module when the
    material is built (it is not on this script's path)."""
    path = REPO / "tools" / "art" / "court" / "tread_material.py"
    spec = importlib.util.spec_from_file_location("contention_tread_material", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_material(albedo, substrate, sets, warp_tex, traffic_tex, name="M_ValeGround", extra=None):
    """M_ValeGround, or with name and extra a trial material on the same graph (#1284, setup_vale_alloy.py): extra(mat) adds its
    passes on the finished ground, before the track pass, which stays last."""
    path = f"{FOLDER}/{name}"
    if eal.does_asset_exist(path):
        # In place: delete_asset is a force delete and would null anything that reads the material.
        mat = unreal.load_asset(path)
        if not isinstance(mat, unreal.Material):
            raise ValueError(f"{path} is not a Material")
        mel.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    g = G(mat)
    wp = g.node(unreal.MaterialExpressionWorldPosition, 12)
    xy = g.node(unreal.MaterialExpressionComponentMask, 11, r=True, g=True, b=False, a=False)
    g.link(wp, "", xy, "")
    metres = g.mul(10, xy, 0.01)                 # world metres: x east, y = -sim y
    mx, my = g.chan(9, metres, "R"), g.chan(9, metres, "G")
    sim_y = g.mul(9, my, -1.0)  # sim y (north); world y is -sim y. One node: the maps' v and the edge distance below both read it.
    # The two maps: u = x / 1024, v = y / 1024 (the first row is the south).
    map_uv = g.vec(8, g.mul(8, mx, 1.0 / MAP_M), g.mul(8, sim_y, 1.0 / MAP_M))
    # #1309: past the map's edges (the terrain skirt, ContentionTerrain::BuildSkirt) the clamped maps repeat their edge texels
    # outwards, which drew the ground as long straight streaks beyond every edge. Out there both maps are read blurred:
    # vale_ground_rules.outside_m and outside_mip_bias as nodes. Inside the map the bias is log2(1) = 0: the maps read as before.

    def max_of(col, a, b):
        return g.op(unreal.MaterialExpressionMax, col, a, b)

    out_x = max_of(9, max_of(9, g.sub(9, 0.0, mx), g.sub(9, mx, MAP_M)), 0.0)
    out_y = max_of(9, max_of(9, g.sub(9, 0.0, sim_y), g.sub(9, sim_y, MAP_M)), 0.0)
    outside_m = max_of(8, out_x, out_y)  # metres past the nearest edge (the larger axis at a corner), 0 inside
    log2 = g.node(unreal.MaterialExpressionLogarithm2, 8)
    g.link(max_of(8, g.mul(8, outside_m, vale_ground_rules.OUTSIDE_BLUR * vale_ground_rules.MAP_TEXELS / MAP_M), 1.0), "", log2, "")
    # #1234: parameters, so a map view can swap in a trial delivery's maps (same size, format and sampling).
    bias = unreal.TextureMipValueMode.TMVM_MIP_BIAS
    alb = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 7, parameter_name="ValeAlbedo", texture=albedo,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, sampler_source=CLAMP, mip_value_mode=bias)
    g.link(map_uv, "", alb, "UVs")
    g.link(log2, "", alb, "Bias")  # the MipBias pin, shortened as the editor shows it
    sub = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 7, parameter_name="ValeSubstrate", texture=substrate,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, sampler_source=CLAMP, mip_value_mode=bias)
    g.link(map_uv, "", sub, "UVs")
    g.link(log2, "", sub, "Bias")
    rough_map, soil_map, mud_map = (g.chan(6, sub, c) for c in "RGB")

    # #1188: the traffic mask. Off (TrafficOn 0) every term below is 0 and soil, mud, colour and roughness are the maps' own.
    on = g.node(unreal.MaterialExpressionScalarParameter, 8, parameter_name="TrafficOn", default_value=0.0)
    span = g.node(unreal.MaterialExpressionScalarParameter, 9, parameter_name="TrafficMapM", default_value=MAP_M)
    traffic_uv = g.vec(8, g.div(8, mx, span), g.div(8, g.mul(8, my, -1.0), span))
    trf = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 7, parameter_name="ValeTraffic", texture=traffic_tex,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, sampler_source=CLAMP)
    g.link(traffic_uv, "", trf, "UVs")
    dist_m = g.mul(6, g.chan(6, trf, "R"), TRAFFIC_REACH_M)
    edge = g.node(unreal.MaterialExpressionSaturate, 5)
    g.link(g.mul(5, g.sub(5, RUT_ZERO_M, dist_m), 1.0 / (RUT_ZERO_M - RUT_FULL_M)), "", edge, "")
    # #1309: and the wheel paths end within TRAFFIC_EDGE_M past the edge (vale_ground_rules.traffic_share; the clamped mask would
    # draw a path that meets the edge as a sharp line out across the blurred ground).
    inside = g.node(unreal.MaterialExpressionSaturate, 5)
    g.link(g.sub(5, 1.0, g.mul(5, outside_m, 1.0 / vale_ground_rules.TRAFFIC_EDGE_M)), "", inside, "")
    on_here = g.mul(5, on, inside)
    rut = g.mul(4, g.mul(4, edge, g.chan(6, trf, "G")), on_here)
    apron = g.mul(4, g.chan(6, trf, "B"), on_here)

    soil = max_of(3, soil_map, max_of(3, g.mul(3, rut, 0.9), g.mul(3, apron, APRON_SOIL)))
    mud = max_of(3, mud_map, g.mul(3, rut, g.add(3, 0.35, g.mul(3, mud_map, 0.65))))

    # A slow warp, so no two reads of a scan line up: a 41 m scan read at unrelated tiles gives a shift in metres, each axis
    # from its own read.
    def warp_axis(tile):
        s = g.tex(7, warp_tex, g.vec(8, g.mul(8, mx, 1.0 / tile), g.mul(8, my, 1.0 / tile)), "mask")
        return g.mul(6, g.sub(6, g.chan(5, s, "R"), 0.5), 2.0 * WARP_M)

    warp_a = g.vec(5, warp_axis(WARP_TILE_M), warp_axis(WARP_TILE_M * 0.61))
    warp_b = g.vec(5, warp_axis(WARP_TILE_M * 0.37), warp_axis(WARP_TILE_M * 0.73))
    cs, sn = math.cos(math.radians(TURN_DEG)), math.sin(math.radians(TURN_DEG))
    ra = g.node(unreal.MaterialExpressionDotProduct, 9)
    rb = g.node(unreal.MaterialExpressionDotProduct, 9)
    g.link(metres, "", ra, "A")
    g.link(g.node(unreal.MaterialExpressionConstant2Vector, 9, r=cs, g=-sn), "", ra, "B")
    g.link(metres, "", rb, "A")
    g.link(g.node(unreal.MaterialExpressionConstant2Vector, 9, r=sn, g=cs), "", rb, "B")
    turned_m = g.vec(8, ra, rb)
    centre = g.node(unreal.MaterialExpressionConstant2Vector, 5, r=0.5, g=0.5)

    ratios, normals = {}, {}
    for key, (aid, tile_a, tile_b, colour, normal) in sets.items():
        mean = g.tex(5, colour, centre, "colour", WRAP, mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_LEVEL, const_mip_value=11.0)
        uv_a = g.mul(6, g.add(6, metres, warp_a), 1.0 / tile_a)
        uv_b = g.mul(6, g.add(6, turned_m, warp_b), 1.0 / tile_b)
        ca, cb = g.tex(4, colour, uv_a, "colour"), g.tex(4, colour, uv_b, "colour")
        # ratio to the scan's mean colour, the two reads multiplied, then the contrast eased by DETAIL
        raw = g.mul(3, g.div(3, ca, mean), g.div(3, cb, mean))
        ratios[key] = g.lerp(2, 1.0, raw, DETAIL)
        na, nb = g.tex(4, normal, uv_a, "normal"), g.tex(4, normal, uv_b, "normal")
        normals[key] = g.add(3, na, g.sub(3, nb, g.const3(3, (0.0, 0.0, 1.0))))

    def mix(parts):
        over_soil = g.lerp(1, parts["grass"], parts["soil"], soil)
        return g.lerp(1, over_soil, parts["mud"], mud)

    ground = g.mul(1, alb, mix(ratios))
    rut_tint = g.node(unreal.MaterialExpressionVectorParameter, 2, parameter_name="RutTint", default_value=unreal.LinearColor(*RUT_TINT, 1.0))
    apron_tint = g.node(unreal.MaterialExpressionVectorParameter, 2, parameter_name="ApronTint",
                        default_value=unreal.LinearColor(*APRON_TINT, 1.0))
    worn = g.lerp(1, ground, g.mul(1, ground, rut_tint, b_out=""), rut)
    base = g.lerp(0, worn, g.mul(0, worn, apron_tint), g.mul(0, apron, APRON_SHARE))
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    flat = g.const3(0, (0.0, 0.0, 1.0))
    nrm = g.lerp(0, flat, mix(normals), NORMAL_NEAR)
    nrm_n = g.node(unreal.MaterialExpressionNormalize, 0)
    g.link(nrm, "", nrm_n, "")
    mel.connect_material_property(nrm_n, "", unreal.MaterialProperty.MP_NORMAL)
    rough = g.lerp(0, rough_map, g.mul(0, rough_map, RUT_WET_ROUGH), g.mul(0, rut, mud_map))
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(g.node(unreal.MaterialExpressionConstant, 0, r=SPECULAR), "", unreal.MaterialProperty.MP_SPECULAR)
    # #1235: Codex's track pass (TREAD.md 4), last, on the finished colour, roughness and normal: TreadMask, TreadArea, TreadAmount
    # (default 0: the ground draws as without it). The neutral default mask is the traffic default (R 255, G 0, B 0).
    if extra is not None:
        extra(mat)  # #1284: a trial's passes, between the ground and the track pass
    tread_pass().connect(mat, traffic_tex)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


def run():
    albedo_name, substrate_name = vale_ground_rules.variant_names(VARIANT)  # refuses a tag that is not a plain name
    src = delivery()
    info = verify(src)
    albedo = import_texture(src / info["albedo"]["file"], albedo_name, "colour")
    substrate = import_texture(src / info["substrate"]["file"], substrate_name, "mask")
    if VARIANT:
        # A trial delivery: its two maps only, beside the default ones; M_ValeGround draws them through a material instance.
        print("CONTENTION vale ground variant ready:", f"{FOLDER}/{albedo_name}", f"{FOLDER}/{substrate_name}", "from", src)
        return
    sets = {}
    for key, (aid, tile_a, tile_b) in SETS.items():
        base = CC0 / aid / f"{aid}_2K-JPG_"
        colour = import_texture(str(base) + "Color.jpg", f"T_{aid}_Color", "colour")
        normal = import_texture(str(base) + "NormalDX.jpg", f"T_{aid}_NormalDX", "normal")
        sets[key] = (aid, tile_a, tile_b, colour, normal)
    warp_tex = import_texture(str(CC0 / WARP_SET / f"{WARP_SET}_2K-JPG_Displacement.jpg"), f"T_{WARP_SET}_Height", "mask")
    build_material(albedo, substrate, sets, warp_tex, traffic_default())
    print("CONTENTION vale ground ready:", f"{FOLDER}/M_ValeGround", "from", src)


if __name__ in ("__main__", "__builtin__"):
    run()
