"""Surfaces of the TownEdge scene (#731): textured materials from CC0 sets and our own #705 sets, built by script (CLAUDE.md rule 5).

Imported by setup_town_edge.py (editor Python). Creates under /Game/TownEdge:
  Tex/T_<Set>_{BC,N}   CC0 colour and normal maps (ambientCG: public-domain licence, listed in docs/art-licences or the PR body) imported as
                       sRGB colour and DirectX normal maps; the masks and the variation texture of town_edge_ground.py (linear, clamp or wrap)
  M_TownSurf           one set, mapped by the mesh's UV in metres (setup_town_edge.write_obj), Tint x macro variation x two scales of the set;
                       the tint is the calibrated albedo: target colour / the set's own mean, so the set's pattern rides on the target's value
  M_TownSplat          the open ground: seven sets blended by the masks of town_edge_ground.py, world-aligned, large-scale variation
  MI/MIS_*             instances (one per set and tint)
"""
import json
import os
import zlib

import unreal

import level_rig

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = "/Game/TownEdge"
TEX = DIR + "/Tex"
GROUND_OUT = os.path.normpath(os.path.join(HERE, "..", "..", "Saved", "TownEdge", "ground"))
CC0 = os.environ.get("CONTENTION_CC0")      # the ambientCG folder (CLAUDE.md "Machines")
R21_TEX = "/Game/Environment/Buildings/Textures/T_R21_{}_{}"
ALBEDO_GAIN = 1.06     # as setup_town_edge.ALBEDO_GAIN

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
TS = unreal.MaterialExpressionTextureSampleParameter2D
SAMPLER = unreal.MaterialSamplerType

_cache = {}


def ground_file(name):
    """A file `python tools/unreal/town_edge_ground.py write` made (read when first needed: importing this module needs no ground maps)."""
    if name not in _cache:
        path = os.path.join(GROUND_OUT, name)
        if not os.path.exists(path):
            raise RuntimeError(f"{path} is missing: run `python tools/unreal/town_edge_ground.py write` first")
        _cache[name] = json.load(open(path, encoding="utf-8"))
    return _cache[name]


def srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def import_texture(path, name, kind):
    """kind: colour (sRGB), normal (DirectX normal map), mask (linear, clamp), vary (linear grey, wrap)."""
    asset = f"{TEX}/{name}"
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", TEX)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", False)
    assets.import_asset_tasks([t])
    tex = unreal.load_asset(asset)
    if tex is None:
        raise RuntimeError(f"import of {path} produced no texture")
    if kind == "colour":
        level_rig.setp(tex, srgb=True)
    elif kind == "normal":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
    else:
        level_rig.setp(tex, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_MASKS if kind != "mask" else unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
        if kind == "mask":
            level_rig.setp(tex, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    eal.save_loaded_asset(tex)
    return tex


def cc0_set(key):
    """Colour and normal textures of the CC0 set the ground table names for `key`."""
    if not CC0:
        raise RuntimeError("set CONTENTION_CC0 to the ambientCG folder before running setup_town_edge.py")
    name = ground_file("means.json")["sets"][key]
    base = f"{CC0}/{name}/{name}_2K-JPG"
    return import_texture(base + "_Color.jpg", f"T_{name}_BC", "colour"), import_texture(base + "_NormalDX.jpg", f"T_{name}_N", "normal")


class G:
    """A tiny material graph builder: a value is a (node, output) pair; a failed link raises."""

    def __init__(self, mat):
        self.m = mat
        self.y = 0

    def n(self, cls, **props):
        e = mel.create_material_expression(self.m, cls, -800, self.y)
        self.y += 110
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.m.get_name()}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def op(self, cls, **ins):
        e = self.n(cls)
        for k, v in ins.items():
            self.link(v[0], v[1], e, k)
        return (e, "")

    def const(self, v):
        return (self.n(unreal.MaterialExpressionConstant, r=float(v)), "")

    def _bin(self, cls, a, b):
        if isinstance(a, (int, float)):
            a = self.const(a)
        if not isinstance(b, tuple):
            e = self.n(cls, const_b=float(b))
            self.link(a[0], a[1], e, "A")
            return (e, "")
        return self.op(cls, A=a, B=b)

    def mul(self, a, b):
        return self._bin(unreal.MaterialExpressionMultiply, a, b)

    def add(self, a, b):
        return self._bin(unreal.MaterialExpressionAdd, a, b)

    def lerp(self, a, b, t):
        if not isinstance(t, tuple):
            e = self.n(unreal.MaterialExpressionLinearInterpolate, const_alpha=float(t))
            self.link(a[0], a[1], e, "A")
            self.link(b[0], b[1], e, "B")
            return (e, "")
        return self.op(unreal.MaterialExpressionLinearInterpolate, A=a, B=b, Alpha=t)

    def _unary(self, cls, a):
        e = self.n(cls)
        self.link(a[0], a[1], e, "")
        return (e, "")

    def sat(self, a):
        return self._unary(unreal.MaterialExpressionSaturate, a)

    def mask(self, a, chan):
        e = self.n(unreal.MaterialExpressionComponentMask, r=chan == "r", g=chan == "g", b=chan == "b", a=chan == "a")
        self.link(a[0], a[1], e, "")
        return (e, "")

    def mask2(self, a, chans="rg"):
        e = self.n(unreal.MaterialExpressionComponentMask, r="r" in chans, g="g" in chans, b="b" in chans, a=False)
        self.link(a[0], a[1], e, "")
        return (e, "")

    def append2(self, a, b):
        return self.op(unreal.MaterialExpressionAppendVector, A=a, B=b)

    def vec(self, name, rgba):
        return (self.n(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*rgba)), "")

    def scalar(self, name, v):
        return (self.n(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(v)), "")

    def tex(self, name, sampler, default, uv):
        e = self.n(TS, parameter_name=name, sampler_type=sampler, texture=default)
        self.link(uv[0], uv[1], e, "UVs")
        return e


def finish(mat):
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def new_material(name):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())


def world_uv(g, metres):
    """World XY in metres / `metres` (the engine's units are cm)."""
    w = g.n(unreal.MaterialExpressionWorldPosition)
    return g.mul(g.mask2((w, ""), "rg"), 1.0 / (metres * 100.0))


def build_surface_master(default_tex):
    """M_TownSurf. The mesh's UV0 is in metres. Parameters: BC, N, Tile (m), Tint, Vary (macro strength), Rough (multiplier), Rep (second scale ratio)."""
    mat = new_material("M_TownSurf")
    level_rig.setp(mat, two_sided=True, used_with_nanite=True)
    g = G(mat)
    uv0 = (g.n(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0), "")
    tile = g.scalar("InvTile", 0.25)
    uv = g.mul(uv0, tile)
    bc, nrm = default_tex
    s1 = g.tex("BC", SAMPLER.SAMPLERTYPE_COLOR, bc, uv)
    # second scale, rotated by an irrational-ish offset: the pattern does not repeat in step with the first, so no tiling shows from the camera
    uv2 = g.add(g.mul(uv, 0.2137), g.append2(g.const(0.37), g.const(0.19)))
    s2 = g.tex("BC2", SAMPLER.SAMPLERTYPE_COLOR, bc, uv2)
    detail = g.lerp((s1, "RGB"), (s2, "RGB"), 0.3)
    # macro variation from the world position: 150 m and 31 m, the grey noise texture
    vary_tex = unreal.load_asset(f"{TEX}/T_TownVary")
    va = g.tex("Vary", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, vary_tex, world_uv(g, 150.0))
    vb = g.tex("Vary2", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, vary_tex, g.add(world_uv(g, 31.0), g.append2(g.const(0.31), g.const(0.57))))
    v = g.add(g.mul((va, "R"), 0.6), g.mul((vb, "R"), 0.4))
    amount = g.scalar("VaryAmount", 0.18)
    macro = g.add(g.mul(g.add(v, -0.5), g.mul(amount, 2.0)), 1.0)
    tint = g.vec("Tint", (1, 1, 1, 1))
    col = g.mul(g.mul(detail, (tint[0], "")), macro)
    n_s = g.tex("N", SAMPLER.SAMPLERTYPE_NORMAL, nrm, uv)
    rough = g.scalar("Rough", 0.85)
    mel.connect_material_property(col[0], col[1], unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(n_s, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(rough[0], rough[1], unreal.MaterialProperty.MP_ROUGHNESS)
    finish(mat)
    return mat


SPLAT_CLASSES = ("grass", "litter", "soil", "gravel", "stubble", "path", "mud")


def build_splat_master(tex):
    """M_TownSplat: the open ground. Masks A (R dry grass, G litter, B soil, A gravel) and B (R stubble, G path, B mud) from town_edge_ground.py,
    seven CC0 sets at 4.1 m (a second scale at 0.9 m on the grass, so grass has a close grain and a broad one), large-scale variation of the
    grass-to-dry mix from the grey noise at 150 m and 37 m. Outside the masks' rectangle the clamp gives the grass."""
    mat = new_material("M_TownSplat")
    level_rig.setp(mat, two_sided=True, used_with_nanite=True)
    g = G(mat)
    mask_a = unreal.load_asset(f"{TEX}/T_TownMaskA")
    mask_b = unreal.load_asset(f"{TEX}/T_TownMaskB")
    vary_tex = unreal.load_asset(f"{TEX}/T_TownVary")
    ex = ground_file("extent.json")
    w = g.n(unreal.MaterialExpressionWorldPosition)
    wx = g.mul(g.mask((w, ""), "r"), 0.01)                     # metres east
    wy = g.mul(g.mask((w, ""), "g"), -0.01)                    # sim metres north: the engine's +Y is south (ContentionCoords)
    mu = g.mul(g.add(wx, -ex["x0"]), 1.0 / (ex["x1"] - ex["x0"]))
    mv = g.mul(g.add(wy, -ex["y0"]), 1.0 / (ex["y1"] - ex["y0"]))
    mv = g.add(g.mul(mv, -1.0), 1.0)                           # image row 0 is the north edge
    muv = g.append2(mu, mv)
    ma = g.tex("MaskA", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, mask_a, muv)
    mb = g.tex("MaskB", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, mask_b, muv)
    pos = g.append2(wx, wy)
    va = g.tex("Vary", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, vary_tex, g.mul(pos, 1.0 / 150.0))
    vb = g.tex("Vary2", SAMPLER.SAMPLERTYPE_LINEAR_COLOR, vary_tex, g.add(g.mul(pos, 1.0 / 37.0), g.append2(g.const(0.31), g.const(0.57))))
    v = g.add(g.mul((va, "R"), 0.6), g.mul((vb, "R"), 0.4))

    def sample(key, metres, rep=0.0):
        t = tex[key][0]
        uv = g.mul(pos, 1.0 / metres)
        s = g.tex("T_" + key, SAMPLER.SAMPLERTYPE_COLOR, t, uv)
        out = (s, "RGB")
        if rep:
            s2 = g.tex("T_" + key + "2", SAMPLER.SAMPLERTYPE_COLOR, t, g.add(g.mul(pos, 1.0 / rep), g.append2(g.const(0.43), g.const(0.11))))
            out = g.lerp(out, (s2, "RGB"), 0.4)
        return out

    def tint(key):
        return g.vec("Tint_" + key, (1, 1, 1, 1))

    grass = g.mul(sample("grass", 4.1, 0.9), (tint("grass")[0], ""))
    dry = g.mul(sample("grass", 3.3, 0.7), (tint("dry")[0], ""))
    mix = g.sat(g.add(g.add(g.mask((ma, "RGBA"), "r"), g.mul(g.add(v, -0.5), 1.1)), 0.2))      # dry grass where painted, and where the broad noise says so (a late-autumn bias)
    ground = g.lerp(grass, dry, mix)
    for key, wgt in (("litter", g.mask((ma, "RGBA"), "g")), ("soil", g.mask((ma, "RGBA"), "b")), ("gravel", g.mask((ma, "RGBA"), "a")),
                     ("stubble", g.mask((mb, "RGBA"), "r")), ("path", g.mask((mb, "RGBA"), "g")), ("mud", g.mask((mb, "RGBA"), "b"))):
        c = g.mul(sample(key, 4.1), (tint(key)[0], ""))
        # the weight is modulated by the broad noise so a patch is not one density
        wv = g.sat(g.mul(wgt, g.add(g.mul(g.add(v, -0.5), 0.8), 1.0)))
        ground = g.lerp(ground, c, wv)
    rough = g.const(0.92)
    mel.connect_material_property(ground[0], ground[1], unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough[0], rough[1], unreal.MaterialProperty.MP_ROUGHNESS)
    finish(mat)
    return mat


def tint_for(key, target_srgb):
    """Albedo (linear) the set must have on average, as the target shows it, divided by the set's mean: the Tint parameter."""
    m = ground_file("means.json")["mean_linear"][key]
    alb = [min(0.8, max(0.03, srgb_to_linear(c) * ALBEDO_GAIN)) for c in target_srgb]
    return [max(0.05, min(6.0, a / max(mm, 1e-3))) for a, mm in zip(alb, m)]


_mi = {}


def surf_instance(master, name, tex, tile_m, tint, rough=0.85, vary=0.18):
    """An instance of M_TownSurf: the set's BC and N textures, the tile size in metres, the tint (linear), roughness and macro variation."""
    key = (name, tile_m, tuple(round(t, 3) for t in tint), rough, vary)
    if key in _mi:
        return _mi[key]
    # the asset id carries a hash of everything that makes the instance different, so two instances never share one id (review-lessons 12)
    inst_name = f"MIS_{name}_{zlib.crc32(repr(key).encode()):08x}"
    path = f"{DIR}/MI/{inst_name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mic = assets.create_asset(inst_name, f"{DIR}/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mic.set_editor_property("parent", master)
    mel.set_material_instance_texture_parameter_value(mic, "BC", tex[0])
    mel.set_material_instance_texture_parameter_value(mic, "BC2", tex[0])
    mel.set_material_instance_texture_parameter_value(mic, "N", tex[1])
    mel.set_material_instance_scalar_parameter_value(mic, "InvTile", 1.0 / tile_m)
    mel.set_material_instance_scalar_parameter_value(mic, "Rough", rough)
    mel.set_material_instance_scalar_parameter_value(mic, "VaryAmount", vary)
    mel.set_material_instance_vector_parameter_value(mic, "Tint", unreal.LinearColor(*tint, 1.0))
    mel.update_material_instance(mic)
    eal.save_loaded_asset(mic)
    _mi[key] = mic
    return mic


def r21(setname):
    """The #705 set's colour and normal maps (our own generated textures)."""
    bc = unreal.load_asset(R21_TEX.format(setname, "BC"))
    n = unreal.load_asset(R21_TEX.format(setname, "N"))
    if bc is None or n is None:
        raise RuntimeError(f"the #705 set {setname} is missing under /Game/Environment/Buildings/Textures (T_R21_{setname}_BC / _N)")
    return bc, n


def import_common():
    """The three generated textures (masks and variation), once."""
    import_texture(os.path.join(GROUND_OUT, "mask_a.png"), "T_TownMaskA", "mask")
    import_texture(os.path.join(GROUND_OUT, "mask_b.png"), "T_TownMaskB", "mask")
    import_texture(os.path.join(GROUND_OUT, "vary.png"), "T_TownVary", "vary")
