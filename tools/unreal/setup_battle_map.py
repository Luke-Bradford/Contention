"""Build the battle map's look (#3, #221) by script (CLAUDE.md rule 5): ground materials, lighting and atmosphere.

Run headless from the repo root (CONTENTION_CC0 = the ambientCG folder that tools/assets/fetch_cc0.py fills):
  set CONTENTION_CC0=D:/Contention/tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="tools/unreal/setup_battle_map.py" -unattended

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/Ground/   CC0 ambientCG textures and two materials:
      M_Terrain     the lit map ground (#221). AContentionMapView builds the ground mesh from the sim's grid at run
                    time and writes each vertex's terrain-class shares into its streams (ContentionTerrainMesh.h):
                    vertex colour RGBA = field, forest, marsh, urban; UV0 = road, track; UV1 = water; open = the rest.
                    The material height-blends one CC0 layer per class, world-aligned, with two-scale sampling and a
                    large-scale brightness/tint variation so tiling does not show from the RTS camera.
  /Game/Maps/Battle           overcast daylight: soft low sun, sky atmosphere, sky light, overcast volumetric clouds,
                              height fog with volumetric fog, and a post-process volume (exposure, mild cool grade,
                              vignette, no grain). No ground mesh: the map view draws the ground and its skirt.
                              The level belongs to this script: every run removes all its actors and respawns them,
                              so change the LOOK table here rather than placing actors by hand.

Every look constant is in the LOOK table below (the lighting half of it is level_rig.OVERCAST, shared with the
look-dev level), so a tuning pass edits one place.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder: the lighting rig shared with setup_lookdev_map.py)

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
GROUND_DIR = "/Game/Environment/Ground"
MAP_PATH = "/Game/Maps/Battle"

# Terrain layers. Each sim terrain class (simcore/grid.h TerrainClass) is one layer, or is split into several by the
# ground paint the map view writes from the dressing plan (#293, ContentionTerrainMesh.h FPaint):
#   field -> fallow / stubble / ploughed / wheat (by UV1.y);  urban -> garden / paving / yard (UV2, the rest is yard);
#   verge and shoulder (UV3) are weights of their own that open ground gives way to.
# set = ambientCG id; tile = metres per texture repeat; tint multiplies the CC0 colour toward an overcast Central European
# palette; rough = the lowest roughness (the texture spans rough..1), so damp grass never turns into a mirror at grazing
# angles. Optional: mix = (second set, tile, share) blended into the colour ("patch": through the macro mask instead);
# rows = (axis, period m, row colour, strength): crop rows or furrows, faded out with distance; furrow = normal tilt;
# wet = how readily puddles form there (0..1).
LAYERS = [
    {"name": "open", "set": "Grass004", "tile": 3.0, "tint": (0.62, 0.62, 0.46), "rough": 0.8, "dry": True},
    # Uncut verge and field-edge grass (#293): paler and yellower than the meadow, so strips along hedges and roads read.
    {"name": "verge", "set": "Grass004", "tile": 3.0, "tint": (0.80, 0.72, 0.50), "rough": 0.85,
     "mix": ("Ground109", 4.0, 0.45)},
    {"name": "garden", "set": "Grass004", "tile": 2.5, "tint": (0.54, 0.58, 0.40), "rough": 0.8, "dry": True},
    # Fields by kind (dressing.json field_* items): weedy fallow, straw stubble in rows, wet ploughing, sprouting wheat.
    {"name": "fallow", "set": "Ground109", "tile": 4.0, "tint": (0.72, 0.62, 0.46), "rough": 0.8,
     "mix": ("Grass004", 3.0, 0.35)},
    {"name": "stubble", "set": "Ground054", "tile": 4.0, "tint": (0.62, 0.53, 0.38), "rough": 0.85,
     "mix": ("Ground109", 4.0, 0.35),
     "rows": ("y", 0.7, (0.30, 0.25, 0.19), 0.45), "tram": ((0.34, 0.28, 0.20), 0.5)},
    {"name": "ploughed", "set": "Ground106", "tile": 4.5, "tint": (0.42, 0.34, 0.28), "rough": 0.6,
     "rows": ("x", 0.9, (0.16, 0.13, 0.10), 0.55), "furrow": 0.7, "wet": 0.3},
    {"name": "wheat", "set": "Ground106", "tile": 4.5, "tint": (0.52, 0.44, 0.35), "rough": 0.75,
     "rows": ("y", 0.45, (0.14, 0.20, 0.07), 0.55), "tram": ((0.36, 0.30, 0.22), 0.7)},
    # Wet leaf litter and needles under the trees (#222, dressing.json woods -> leaf_litter).
    {"name": "forest", "set": "ScatteredLeaves009", "tile": 3.0, "tint": (0.30, 0.28, 0.26), "rough": 0.8},
    {"name": "marsh", "set": "Ground109", "tile": 4.0, "tint": (0.36, 0.40, 0.30), "rough": 0.35, "wet": 0.35},
    # Built-up ground: the farmyard's mud, the village's bare yards round the houses, gardens, pavements and paths.
    {"name": "yard", "set": "Ground110", "tile": 4.0, "tint": (0.40, 0.37, 0.33), "rough": 0.5, "wet": 0.45},
    {"name": "paving", "set": "PavingStones151", "tile": 2.5, "tint": (0.70, 0.68, 0.64), "rough": 0.65, "wet": 0.1},
    # Road shoulders and the gravel yards at the shop and workshop.
    {"name": "shoulder", "set": "Gravel043", "tile": 2.0, "tint": (0.74, 0.71, 0.66), "rough": 0.75, "wet": 0.3},
    # Patched rural asphalt: worn light-grey surface with darker patches.
    {"name": "road", "set": "Asphalt031", "tile": 5.0, "tint": (0.52, 0.52, 0.51), "rough": 0.6,
     "mix": ("Road012A", 6.0, "patch"), "wet": 0.1},
    {"name": "track", "set": "Ground112", "tile": 3.0, "tint": (0.60, 0.54, 0.47), "rough": 0.7, "wet": 0.7},
    {"name": "water", "set": None, "colour": (0.015, 0.02, 0.02), "rough": 0.06},
]
DRY_SET = "Ground109"      # worn, dry patches through the open grass
MACRO_SET = "Ground054"    # its height map is the large-scale variation mask
LOOK = {
    "blend_depth": 0.12,          # height-blend softness at class edges (0 = hard, 1 = plain linear)
    "macro_tiles_m": (97.0, 31.0),
    "macro_brightness": (0.78, 1.12),
    "dry_patch_threshold": 0.55,  # higher = fewer worn, dry stretches in the grass (on the 97 m mask)
    "dry_patch_gain": 3.0,        # lower = softer edges to those stretches
    "specular": 0.35,
    "far_tile_scale": 5.3,        # second, larger sample of each layer to break up repeats
    "rows_fade_m": (35.0, 80.0),  # crop rows and furrows fade to their average colour over this camera distance
    "puddle_tiles_m": 9.0,        # puddle mask scale (on the macro set's height map)
    "puddle_threshold": 0.74,     # higher = fewer puddles; wet layers lower it by up to puddle_wet_reach
    "puddle_wet_reach": 0.14,
    "patch_threshold": 0.62,      # road patches where the 31 m macro mask is above this
    # Grass hue field, mottle and desaturation (#665): hue_field_* remap the 97 m mask to 0..1; green and straw are the
    # two multipliers it blends between.
    "hue_field_low": 0.40, "hue_field_gain": 3.0, "hue_green": (0.92, 1.0, 0.86), "hue_straw": (1.16, 1.0, 0.72),
    "mottle": (0.84, 1.12), "grass_desaturate": 0.3,
    **level_rig.OVERCAST,         # sun, sky, fog, clouds, exposure and grade: shared with the look-dev level
    # Picture tuning for the village look pass (#665), battle map only: the overcast defaults left the haze lifting the
    # blacks (p1 luma 66 at 150 m, wanted near 10-30) and the pale walls at 237 in the low sun (wanted under 225).
    # Fog starts later and thins; exposure sits half a stop lower; a little more contrast.
    "fog_density": 0.0035, "fog_start_cm": 4000.0, "exposure_bias": -0.3, "contrast": 1.12,
    # Ground from the baked mask (#665, ContentionGroundMask.h: R wear, G field, B metres in from a field's edge, A hedge
    # foot). Distances in metres.
    "crop_margin_m": 1.9,         # uncropped grass between a field's edge (hedge, road) and its crop
    "crop_edge_noise_m": 1.5,     # the crop's edge wanders by up to half this (#883), a ragged boundary, not a ruled line
    "headland_m": 4.0,            # the turning strip round a field: rows run across the field's rows here
    "tram_spacing_m": 24.0, "tram_width_m": 0.8,   # sprayer tramlines, parallel to the rows
    "far_row_scale": 4.0,         # at distance the rows give way to coarse banding at this many row periods
    "field_tint": ((0.88, 0.94, 1.06), (1.12, 1.05, 0.90)),  # per-field hash blends between these multipliers
    "wear_colour_gain": 1.0, "wear_edge_noise": 0.8, "wear_edge_gain": 5.0,
    "road_edge_noise": 0.9, "road_edge_gain": 5.0,
    "hedge_foot": (0.62, 0.55, 0.45),             # leaf litter under hedges: multiplier on the grass colour
    "hedge_foot_strength": 0.55,
    "grass_micro_tile_m": 0.45, "grass_micro_strength": 0.9,
    # Sub-cell ground from the vector mask (#883, ContentionGroundMask.h: GroundMask2 and GroundMoisture). Metres.
    "asphalt_edge_noise_m": 0.7,  # a broken asphalt edge: the edge wanders by up to half this
    "edge_wear_m": 0.5, "edge_wear_dark": 0.72,   # the worn lip just inside the asphalt edge: multiplier on the colour
    "shoulder_m": 0.9,            # gravel shoulder outside the asphalt
    "road_verge_m": 3.4,          # rough verge outside the shoulder, in open country (not inside the village paving)
    "track_verge_m": 1.4,
    "mown": (0.92, 1.05, 0.88),   # colour multiplier on mown lawn (greener, even), less mottle
    "mown_mottle": 0.35,
    "rough_straw": 0.2,           # extra straw hue on rough grass outside the plots
    "wet_tint": (0.72, 0.84, 0.72), "dry_tint": (1.18, 1.12, 0.92), "wet_puddle": 0.10,
    "rut_dark": 0.5, "rut_puddle": 0.28,
}

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
SHARED_WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS


def import_texture(path, dest_name, kind):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = GROUND_DIR
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    tex = unreal.load_asset(f"{GROUND_DIR}/{dest_name}")
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    eal.save_loaded_asset(tex)
    return tex


_TEXTURE_SETS = {}  # ambientCG id -> imported textures, so a set used by two layers is imported once


def texture_set(aid):
    if aid not in _TEXTURE_SETS:
        base = f"{CC0}/{aid}/{aid}_2K-JPG_"
        _TEXTURE_SETS[aid] = {
            "color": import_texture(base + "Color.jpg", f"T_{aid}_Color", "color"),
            "normal": import_texture(base + "NormalDX.jpg", f"T_{aid}_Normal", "normal"),
            "rough": import_texture(base + "Roughness.jpg", f"T_{aid}_Roughness", "mask"),
            "height": import_texture(base + "Displacement.jpg", f"T_{aid}_Height", "mask"),
        }
    return _TEXTURE_SETS[aid]


class Graph:
    """Small helper over MaterialEditingLibrary: nodes laid out in columns, links checked."""

    def __init__(self, mat):
        self.mat = mat
        self.row = {}

    def node(self, cls, col, **props):
        y = self.row.get(col, 0)
        self.row[col] = y + 140
        e = mel.create_material_expression(self.mat, cls, -300 * col, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def op(self, cls, col, a, b, a_out="", b_out=""):
        """Binary maths node; a and b are nodes, or floats for const_a / const_b."""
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

    def maxi(self, col, a, b, a_out="", b_out=""):
        return self.op(unreal.MaterialExpressionMax, col, a, b, a_out, b_out)

    def lerp(self, col, a, b, alpha, a_out="", b_out="", alpha_out=""):
        e = self.node(unreal.MaterialExpressionLinearInterpolate, col)
        for v, out, pin, const in ((a, a_out, "A", "const_a"), (b, b_out, "B", "const_b"),
                                   (alpha, alpha_out, "Alpha", "const_alpha")):
            if isinstance(v, (int, float)):
                e.set_editor_property(const, float(v))
            else:
                self.link(v, out, e, pin)
        return e

    def node_abs(self, col, a, a_out=""):
        e = self.node(unreal.MaterialExpressionAbs, col)
        self.link(a, a_out, e, "")
        return e

    def sat(self, col, a, a_out=""):
        e = self.node(unreal.MaterialExpressionSaturate, col)
        self.link(a, a_out, e, "")
        return e

    def const3(self, col, rgb):
        return self.node(unreal.MaterialExpressionConstant3Vector, col, constant=unreal.LinearColor(*rgb, 1.0))

    def sample(self, col, tex, uv, kind="color"):
        st = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
              "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
              "mask": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind]
        s = self.node(unreal.MaterialExpressionTextureSample, col, texture=tex, sampler_type=st,
                      sampler_source=SHARED_WRAP)
        self.link(uv, "", s, "UVs")
        return s


def build_terrain_material():
    path = f"{GROUND_DIR}/M_Terrain"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_Terrain", GROUND_DIR, unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(mat)

    # World-aligned UVs in metres (x east, y south in Unreal; orientation does not matter for ground textures).
    wp = g.node(unreal.MaterialExpressionWorldPosition, 12)
    xy = g.node(unreal.MaterialExpressionComponentMask, 11, r=True, g=True, b=False, a=False)
    g.link(wp, "", xy, "")
    metres = g.mul(10, xy, 0.01)
    uvs = {}

    def uv(tile_m):
        if tile_m not in uvs:
            uvs[tile_m] = g.mul(9, metres, 1.0 / tile_m)
        return uvs[tile_m]

    cx = g.node(unreal.MaterialExpressionComponentMask, 6, r=True, g=False, b=False, a=False)
    cy = g.node(unreal.MaterialExpressionComponentMask, 6, r=False, g=True, b=False, a=False)
    for m in (cx, cy):
        g.link(metres, "", m, "")

    samples = {}  # (set, map, tile) -> node: layers that share a set and scale share the sample

    def sample(aid, key, tile_m, kind="color"):
        k = (aid, key, tile_m)
        if k not in samples:
            samples[k] = g.sample(8, texture_set(aid)[key], uv(tile_m), kind)
        return samples[k]

    # Large-scale variation masks, and the puddle mask.
    macro_a = sample(MACRO_SET, "height", LOOK["macro_tiles_m"][0], "mask")
    macro_b = sample(MACRO_SET, "height", LOOK["macro_tiles_m"][1], "mask")
    puddle_n = sample(MACRO_SET, "height", LOOK["puddle_tiles_m"], "mask")

    # Distance fade for fine procedural detail (crop rows), so it never shimmers from the RTS camera.
    depth = g.node(unreal.MaterialExpressionPixelDepth, 8)
    fade0, fade1 = LOOK["rows_fade_m"]
    near_detail = g.sat(7, g.sub(7, 1.0, g.mul(7, g.sub(7, g.mul(7, depth, 0.01), fade0), 1.0 / (fade1 - fade0))))

    # Vertex streams (ContentionTerrainMesh.h): class shares and the ground paint.
    vc = g.node(unreal.MaterialExpressionVertexColor, 8)
    tcs = [g.node(unreal.MaterialExpressionTextureCoordinate, 8, coordinate_index=i) for i in range(4)]

    def stream(src, ch):
        if src == "vc":
            # VertexColor's default output is RGB only: take the channel's own output (a pass-through add).
            return g.add(7, vc, 0.0, a_out=ch)
        m = g.node(unreal.MaterialExpressionComponentMask, 7, r=ch == "R", g=ch == "G", b=False, a=False)
        g.link(tcs[int(src[2])], "", m, "")
        return m

    field, forest, marsh, urban = (stream("vc", c) for c in "RGBA")
    road, track = stream("uv0", "R"), stream("uv0", "G")
    water, kind = stream("uv1", "R"), stream("uv1", "G")
    garden_p, paving_p = stream("uv2", "R"), stream("uv2", "G")
    verge_p, shoulder = stream("uv3", "R"), stream("uv3", "G")

    # The baked ground mask (#665, ContentionGroundMask.h). MaskOn is 0 until the map view has made the texture (then the
    # ground is the mesh paint alone, as before); the map view sets the texture, its size in metres and MaskOn = 1.
    black = unreal.load_asset("/Engine/EngineResources/Black")
    mask_on = g.node(unreal.MaterialExpressionScalarParameter, 12, parameter_name="MaskOn", default_value=0.0)
    map_m = g.node(unreal.MaterialExpressionScalarParameter, 12, parameter_name="MaskMapM", default_value=1024.0)
    mu = g.op(unreal.MaterialExpressionDivide, 9, cx, map_m)
    mv = g.op(unreal.MaterialExpressionDivide, 9, g.mul(9, cy, -1.0), map_m)  # world +Y is south
    muv = g.node(unreal.MaterialExpressionAppendVector, 8)
    g.link(mu, "", muv, "A")
    g.link(mv, "", muv, "B")
    mk = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 7, parameter_name="GroundMask", texture=black,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
                sampler_source=unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    # (The default texture is sRGB, so the sampler says Color; the map view's texture is linear and clamped, which the
    # sampler source already says: the world group's clamp sampler, so no extra sampler is spent.)
    g.link(muv, "", mk, "UVs")

    def mch(c):
        return g.add(6, mk, 0.0, a_out=c)  # pass-through of one channel

    wear_m, fld_g, edge_b, hedge_a = mch("R"), mch("G"), mch("B"), mch("A")

    # The vector mask's second texture and the moisture map (#883, ContentionGroundMask.h). DetailOn is 0 until the map
    # view has them; then the ground is the first mask and the mesh paint, as before.
    detail_on = g.node(unreal.MaterialExpressionScalarParameter, 12, parameter_name="DetailOn", default_value=0.0)

    def mask_texture(name):
        t = g.node(unreal.MaterialExpressionTextureSampleParameter2D, 7, parameter_name=name, texture=black,
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
                   sampler_source=unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
        g.link(muv, "", t, "UVs")
        return t

    mk2 = mask_texture("GroundMask2")
    mkm = mask_texture("GroundMoisture")

    def mch2(c):
        return g.add(6, mk2, 0.0, a_out=c)

    d_road_m = g.mul(5, g.sub(5, mch2("R"), 0.5), 2.0 * 8.0)    # metres from the asphalt edge, negative inside
    d_track_m = g.mul(5, g.sub(5, mch2("G"), 0.5), 2.0 * 8.0)
    lawn_m = mch2("B")
    rut_m = mch2("A")
    moist = g.lerp(5, 0.5, g.add(5, mkm, 0.0, a_out="R"), detail_on)
    # Edge noise (1.9 m and 0.6 m): ragged road edges, worn strips, crumbling field margins.
    n_edge = g.lerp(5, sample(MACRO_SET, "height", 1.9, "mask"), sample(MACRO_SET, "height", 0.6, "mask"), 0.35,
                    a_out="R", b_out="R")

    def ragged(w, noise_amt, gain):
        return g.sat(5, g.mul(5, g.add(5, g.sub(5, w, 0.55), g.mul(5, g.sub(5, n_edge, 0.5), noise_amt)), gain))

    road_b = ragged(road, LOOK["road_edge_noise"], LOOK["road_edge_gain"])
    track_b = ragged(track, LOOK["road_edge_noise"], LOOK["road_edge_gain"])
    # Vector edges (#883): asphalt and track bodies from the signed distance to their edges, the edge broken by noise.
    # Outside the asphalt: gravel shoulder, then rough verge in open country (not in the village, where paving is).
    en = g.mul(5, g.sub(5, n_edge, 0.5), LOOK["asphalt_edge_noise_m"])
    road_v = g.sat(5, g.mul(5, g.sub(5, 0.0, g.add(5, d_road_m, en)), 6.0))
    track_v = g.sat(5, g.mul(5, g.sub(5, 0.0, g.add(5, d_track_m, g.mul(5, en, 0.6))), 6.0))
    road_b = g.lerp(5, road_b, road_v, detail_on)
    track_b = g.lerp(5, track_b, track_v, detail_on)
    not_paved = g.sat(5, g.sub(5, 1.0, g.mul(5, urban, 2.0)))  # no verge or road gravel inside the village's built-up ground
    shoulder_v = g.mul(5, g.mul(5, g.sat(5, g.mul(5, g.sub(5, LOOK["shoulder_m"], g.sub(5, d_road_m, en)), 3.0)),
                                g.sub(5, 1.0, road_v)), not_paved)
    # The mesh's gravel is the road's own 2 m edge strip (replaced by the vector one) and the gravel yards at the shop and
    # workshop (kept: they are more than 3 m from the asphalt).
    yard_gravel = g.mul(5, shoulder, g.sub(5, 1.0, g.sat(5, g.sub(5, 3.0, d_road_m))))
    shoulder = g.lerp(5, shoulder, g.sat(5, g.add(5, shoulder_v, yard_gravel)), detail_on)
    road_verge = g.mul(5, g.sat(5, g.mul(5, g.sub(5, LOOK["road_verge_m"], g.sub(5, d_road_m, en)), 1.5)),
                       g.mul(5, g.sub(5, 1.0, g.add(5, road_v, shoulder_v)), not_paved))
    track_verge = g.mul(5, g.sat(5, g.mul(5, g.sub(5, LOOK["track_verge_m"], d_track_m), 1.5)), g.sub(5, 1.0, track_v))
    verge_vec = g.sat(5, g.add(5, road_verge, g.mul(5, track_verge, g.sub(5, 1.0, road_v))))
    verge_p = g.lerp(5, verge_p, g.maxi(5, verge_p, verge_vec), detail_on)

    hard = g.add(6, g.add(6, g.add(6, road_b, track_b), urban), water)
    verge = g.mul(6, verge_p, g.sat(6, g.sub(6, 1.0, hard)))
    # Fields: crisp edge and an uncropped margin from the mask (the metres in from the field's edge), the field's rows
    # along its long side, a turning headland whose rows run across, and a hash per field.
    d_m = g.mul(6, edge_b, 12.0)
    is_field = g.sat(6, g.mul(6, fld_g, 500.0))
    # The crop's edge wanders (n_edge): a ragged boundary inside the hedge, not a ruled line (#883).
    ragged_d = g.add(6, d_m, g.mul(6, g.sub(6, n_edge, 0.5), LOOK["crop_edge_noise_m"]))
    crop = g.mul(6, is_field, g.sat(6, g.mul(6, g.sub(6, ragged_d, LOOK["crop_margin_m"]), 5.0)))
    crop = g.lerp(6, 1.0, crop, mask_on)
    field_in = g.lerp(6, field, g.sat(6, g.mul(6, field, 2.0)), mask_on)
    # With the vector mask the field is where its polygon is (to a texel), not where the 2 m mesh corners say.
    field_in = g.lerp(6, field_in, is_field, detail_on)
    margin = g.mul(6, field_in, g.sub(6, 1.0, crop))
    verge = g.add(6, verge, g.mul(6, margin, g.sat(6, g.sub(6, 1.0, hard))))
    field_v = g.mul(6, g.mul(6, field_in, crop), g.sat(6, g.sub(6, 1.0, verge)))
    kind3 = g.mul(6, kind, 3.0)

    def field_kind(n):  # the field share, at kind n; nothing one kind away
        d = g.node(unreal.MaterialExpressionAbs, 6)
        g.link(g.sub(6, kind3, float(n)), "", d, "")
        return g.mul(6, field_v, g.sat(6, g.sub(6, 1.0, d)))

    headland = g.sat(6, g.mul(6, g.sub(6, LOOK["headland_m"], d_m), 4.0))
    axis_x = g.sat(6, g.mul(6, g.sub(6, fld_g, 0.5), 1000.0))  # 1: rows run along x
    # xor with the headland: across the field's rows there
    axis_eff = g.sub(6, g.add(6, axis_x, headland), g.mul(6, g.mul(6, axis_x, headland), 2.0))
    cross = g.lerp(6, cx, cy, axis_eff)  # the coordinate the rows are stripes of: y when they run along x
    fhash = g.node(unreal.MaterialExpressionFrac, 6)
    g.link(g.mul(6, fld_g, 255.0 / 128.0), "", fhash, "")
    cross = g.add(6, cross, g.mul(6, fhash, 17.3))

    # Mown lawn from the vector mask: a threshold of the paint's lawn share, so a lawn's edge is not a 2 m ramp (#883).
    garden_e = g.lerp(6, garden_p, lawn_m, detail_on)
    raw = {
        "verge": verge, "fallow": field_kind(0), "stubble": field_kind(1), "ploughed": field_kind(2),
        "wheat": field_kind(3), "forest": forest, "marsh": marsh,
        "garden": g.mul(6, urban, garden_e), "paving": g.mul(6, urban, paving_p),
        "yard": g.mul(6, urban, g.sat(6, g.sub(6, g.sub(6, g.sub(6, 1.0, garden_e), paving_p), shoulder))),
        "shoulder": shoulder, "road": road_b, "track": track_b, "water": water,
    }
    others = None
    for k in ("verge", "forest", "marsh", "road", "track", "water", "shoulder"):
        others = raw[k] if others is None else g.add(6, others, raw[k])
    others = g.add(6, g.add(6, others, field_in), urban)
    raw["open"] = g.sat(6, g.sub(6, 1.0, others))

    # Per-layer colour, normal, roughness and a blend height (the colour's brightness).
    luma = g.const3(6, (0.3, 0.59, 0.11))
    layers = {}
    for layer in LAYERS:
        name = layer["name"]
        if layer["set"] is None:
            col = g.const3(5, layer["colour"])
            nrm = g.const3(5, (0.0, 0.0, 1.0))
            rgh = g.node(unreal.MaterialExpressionConstant, 5, r=layer["rough"])
            height = g.node(unreal.MaterialExpressionConstant, 5, r=0.5)
        else:
            aid, tile = layer["set"], layer["tile"]
            near = sample(aid, "color", tile)
            far = sample(aid, "color", tile * LOOK["far_tile_scale"])
            col = g.lerp(4, near, far, 0.5)
            if layer.get("dry"):
                # Worn, dry patches where the large mask peaks.
                dry = sample(DRY_SET, "color", 4.0)
                patch = g.sat(4, g.mul(4, g.sub(4, macro_a, LOOK["dry_patch_threshold"], "R"), LOOK["dry_patch_gain"]))
                col = g.lerp(4, col, dry, patch)
            mix = layer.get("mix")
            if mix:
                other = sample(mix[0], "color", mix[1])
                if mix[2] == "patch":
                    patch = g.mul(4, g.sat(4, g.mul(4, g.sub(4, macro_b, LOOK["patch_threshold"], "R"), 6.0)), 0.45)
                    col = g.lerp(4, col, other, patch)
                else:
                    col = g.lerp(4, col, other, mix[2])
            col = g.mul(3, col, g.const3(3, layer["tint"]))
            nrm = sample(aid, "normal", tile, "normal")
            rows = layer.get("rows")
            if rows:
                _axis, period, row_col, strength = rows  # the axis is per field now (mask G), see `cross`
                cycles = g.mul(4, cross, 1.0 / period)  # Sine/Cosine with period 1 take cycles
                sn = g.node(unreal.MaterialExpressionSine, 4, period=1.0)
                g.link(cycles, "", sn, "")
                stripe = g.sat(4, g.add(4, g.mul(4, sn, 1.6), 0.2))
                # Far away the rows would alias: coarse banding takes over, the same stripes at far_row_scale periods.
                far_sn = g.node(unreal.MaterialExpressionSine, 4, period=1.0)
                g.link(g.mul(4, cross, 1.0 / (period * LOOK["far_row_scale"])), "", far_sn, "")
                far_stripe = g.sat(4, g.add(4, g.mul(4, far_sn, 1.6), 0.2))
                near_amt = g.mul(4, g.mul(4, stripe, strength), g.lerp(4, 0.6, 1.2, n_edge))
                far_amt = g.mul(4, g.mul(4, far_stripe, strength * 0.32), g.lerp(4, 0.55, 1.25, macro_b, alpha_out="R"))
                amount = g.lerp(4, far_amt, near_amt, near_detail)
                col = g.lerp(3, col, g.const3(3, row_col), amount)
                tram = layer.get("tram")
                if tram:
                    # Sprayer tramlines: bare lines parallel to the rows, every tram_spacing_m, not in the headland.
                    sp = LOOK["tram_spacing_m"]
                    ph = g.node(unreal.MaterialExpressionFrac, 4)
                    g.link(g.add(4, g.mul(4, cross, 1.0 / sp), fhash), "", ph, "")
                    dist = g.mul(4, g.node_abs(4, g.sub(4, ph, 0.5)), sp)
                    line = g.sat(4, g.mul(4, g.sub(4, LOOK["tram_width_m"] / 2.0, dist), 3.0))
                    line = g.mul(4, g.mul(4, line, g.sat(4, g.sub(4, 1.0, headland))), tram[1])
                    col = g.lerp(3, col, g.const3(3, tram[0]), line)
                tilt = layer.get("furrow")
                if tilt:
                    # Furrow slopes: tilt the normal across the rows by the ridge's slope (cos of the same phase).
                    cs = g.node(unreal.MaterialExpressionCosine, 4, period=1.0)
                    g.link(cycles, "", cs, "")
                    t = g.mul(4, g.mul(4, cs, tilt), near_detail)
                    across = g.lerp(3, g.const3(3, (1.0, 0.0, 0.0)), g.const3(3, (0.0, 1.0, 0.0)), axis_eff)
                    nrm = g.add(3, nrm, g.mul(3, across, t))
            rgh = g.lerp(4, layer["rough"], 1.0, sample(aid, "rough", tile, "mask"), alpha_out="R")
            dot = g.node(unreal.MaterialExpressionDotProduct, 3)
            g.link(near, "", dot, "A")
            g.link(luma, "", dot, "B")
            height = dot
        layers[name] = {"col": col, "nrm": nrm, "rgh": rgh, "h": height}

    # Height blend: v = w * (0.3 + h); keep only what is within blend_depth of the strongest; renormalise. A layer with
    # zero share stays at zero (the max with 0 after subtracting).
    v = {}
    vmax = None
    for name, L in layers.items():
        v[name] = g.mul(2, raw[name], g.add(2, L["h"], 0.3))
        vmax = v[name] if vmax is None else g.maxi(2, vmax, v[name])
    floor = g.sub(2, vmax, LOOK["blend_depth"])
    s = {}
    total = None
    for name in layers:
        s[name] = g.maxi(1, g.sub(1, v[name], floor), 0.0)
        total = s[name] if total is None else g.add(1, total, s[name])
    inv = g.op(unreal.MaterialExpressionDivide, 1, 1.0, g.maxi(1, total, 1e-4))

    def blend(key):
        acc = None
        for name, L in layers.items():
            term = g.mul(0, L[key], s[name])
            acc = term if acc is None else g.add(0, acc, term)
        return g.mul(0, acc, inv)

    # Puddles (dressing.json mood: wet ground, ~12 % on wet surfaces): where a mid-scale mask peaks, more readily on
    # wet layers (yards, tracks, ploughing); dark, flat and glossy.
    wet = None
    for layer in LAYERS:
        if layer.get("wet"):
            term = g.mul(1, s[layer["name"]], layer["wet"])
            wet = term if wet is None else g.add(1, wet, term)
    wet = g.mul(1, wet, inv)
    rut = g.mul(0, rut_m, detail_on)
    lifted = g.add(0, g.add(0, puddle_n, g.mul(0, wet, LOOK["puddle_wet_reach"]), "R"),
                   g.add(0, g.mul(0, rut, LOOK["rut_puddle"]), g.mul(0, g.mul(0, g.sat(0, g.mul(0, g.sub(0, moist, 0.5), 2.0)), detail_on), LOOK["wet_puddle"])))
    puddle = g.sat(0, g.mul(0, g.sub(0, lifted, LOOK["puddle_threshold"]), 10.0))
    puddle = g.mul(0, puddle, g.sat(0, g.mul(0, g.sub(0, wet, 0.25), 4.0)))  # only on mostly wet ground

    base = blend("col")
    # Broad brightness variation so no two stretches of ground look alike.
    vary = g.lerp(0, LOOK["macro_brightness"][0], LOOK["macro_brightness"][1], macro_b, alpha_out="R")
    base = g.mul(0, base, vary)
    # Each field its own crop stage: the field's hash steers a tint, so neighbours of one kind still differ.
    ftint = g.lerp(0, g.const3(0, LOOK["field_tint"][0]), g.const3(0, LOOK["field_tint"][1]), fhash)
    base = g.lerp(0, base, g.mul(0, base, ftint), g.mul(0, field_v, mask_on))

    # Lived-in grass (#665): the lawns and meadows were one flat green. Three terms on the grass-like layers only:
    #  - a 97 m field steers the hue between a cool green and a dead-grass straw, so each stretch of meadow differs;
    #  - a 9 m mottle (the puddle mask) breaks the grass into clumps of lighter and darker growth;
    #  - the scan's saturation is pulled toward its grey (a winter lawn is not lime).
    grassy = g.sat(0, g.add(0, g.add(0, g.add(0, raw["open"], raw["garden"]), raw["verge"]), raw["fallow"]))
    big = g.sat(0, g.mul(0, g.sub(0, macro_a, LOOK["hue_field_low"], "R"), LOOK["hue_field_gain"]))
    # Mown lawn inside plots against rough grass outside them (#883): the lawn is greener and even, the rough grass strawier.
    mown = g.mul(0, g.mul(0, lawn_m, detail_on), raw["garden"])
    rough = g.mul(0, detail_on, g.sat(0, g.sub(0, 1.0, mown)))
    big = g.sat(0, g.add(0, g.mul(0, big, g.sub(0, 1.0, g.mul(0, mown, 0.85))), g.mul(0, rough, LOOK["rough_straw"])))
    hue = g.lerp(0, g.const3(0, LOOK["hue_green"]), g.const3(0, LOOK["hue_straw"]), big)
    base = g.lerp(0, base, g.mul(0, base, hue), grassy)
    mottle = g.lerp(0, LOOK["mottle"][0], LOOK["mottle"][1], puddle_n, alpha_out="R")
    mottle = g.lerp(0, mottle, 1.0, g.mul(0, mown, 1.0 - LOOK["mown_mottle"]))
    base = g.lerp(0, base, g.mul(0, base, mottle), grassy)
    base = g.lerp(0, base, g.mul(0, base, g.const3(0, LOOK["mown"])), g.mul(0, mown, grassy))
    # Wet hollows and dry rises (#883): wetter ground darker and greener, drier ground paler and strawier.
    wet_amt = g.mul(0, g.sat(0, g.mul(0, g.sub(0, moist, 0.5), 2.0)), detail_on)
    dry_amt = g.mul(0, g.sat(0, g.mul(0, g.sub(0, 0.5, moist), 2.0)), detail_on)
    base = g.lerp(0, base, g.mul(0, base, g.const3(0, LOOK["wet_tint"])), g.mul(0, wet_amt, grassy))
    base = g.lerp(0, base, g.mul(0, base, g.const3(0, LOOK["dry_tint"])), g.mul(0, dry_amt, grassy))
    grey = g.node(unreal.MaterialExpressionDotProduct, 0)
    g.link(base, "", grey, "A")
    g.link(luma, "", grey, "B")
    base = g.lerp(0, base, grey, g.mul(0, grassy, LOOK["grass_desaturate"]))
    # Worn, bare ground (#665): beside roads and tracks, at gates, round every building (mask R), ragged at the edge.
    # Not on hard surfaces, paving or water. It takes the track layer's earth, normal and roughness.
    off_wear = g.add(0, g.add(0, g.add(0, road_b, track_b), water), g.add(0, raw["paving"], shoulder))
    wearable = g.sat(0, g.sub(0, 1.0, off_wear))
    wear = g.mul(0, g.sat(0, g.mul(0, g.sub(0, g.sub(0, wear_m, 0.3), g.mul(0, g.sub(0, n_edge, 0.5), LOOK["wear_edge_noise"])),
                                   LOOK["wear_edge_gain"])), g.mul(0, wearable, mask_on))
    wear = g.mul(0, wear, 0.7)
    base = g.lerp(0, base, g.mul(0, layers["track"]["col"], LOOK["wear_colour_gain"]), wear)
    # Leaf litter and shade at the foot of hedges and walls (mask A).
    foot = g.mul(0, g.mul(0, hedge_a, mask_on), g.mul(0, wearable, LOOK["hedge_foot_strength"]))
    base = g.lerp(0, base, g.mul(0, base, g.const3(0, LOOK["hedge_foot"])), foot)
    base = g.lerp(0, base, g.mul(0, base, 1.0 - LOOK["rut_dark"]), rut)  # wheel ruts: dark churned earth
    base = g.lerp(0, base, g.mul(0, base, 0.35), puddle)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    # Blade relief on lawns and meadows near the camera: a fine grass normal added to the layer normal.
    micro = sample("Grass004", "normal", LOOK["grass_micro_tile_m"], "normal")
    micro_amt = g.mul(0, g.mul(0, grassy, near_detail), LOOK["grass_micro_strength"])
    micro_amt = g.mul(0, micro_amt, g.sub(0, 1.0, wear))
    nrm = g.add(0, blend("nrm"), g.mul(0, g.sub(0, micro, g.const3(0, (0.0, 0.0, 1.0))), micro_amt))
    nrm = g.lerp(0, nrm, layers["track"]["nrm"], wear)
    nrm = g.lerp(0, nrm, g.const3(0, (0.0, 0.0, 1.0)), puddle)
    nrm_n = g.node(unreal.MaterialExpressionNormalize, 0)
    g.link(nrm, "", nrm_n, "")
    mel.connect_material_property(nrm_n, "", unreal.MaterialProperty.MP_NORMAL)
    rgh = g.lerp(0, blend("rgh"), layers["track"]["rgh"], wear)
    mel.connect_material_property(g.lerp(0, rgh, 0.3, puddle), "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = g.node(unreal.MaterialExpressionConstant, 0, r=LOOK["specular"])
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_map():
    level_rig.open_empty_level(MAP_PATH)
    level_rig.spawn_lighting(LOOK)
    level_rig.spawn(unreal.PlayerStart, (0, -20000, 200))
    level_rig.save_level(MAP_PATH)


build_terrain_material()
build_map()
print("CONTENTION battle map ready:", MAP_PATH)
