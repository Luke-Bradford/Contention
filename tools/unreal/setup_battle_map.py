"""Build the battle map's look (#3, #221) by script (CLAUDE.md rule 5): ground materials, lighting and atmosphere.

Run headless from the repo root (CONTENTION_CC0 = the ambientCG folder that tools/assets/fetch_cc0.py fills):
  set CONTENTION_CC0=D:/Tools/cc0/ambientcg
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

Every look constant is in the LOOK table below, so a tuning pass edits one place.
"""
import os

import unreal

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
     "rows": ("y", 0.7, (0.30, 0.25, 0.19), 0.45)},
    {"name": "ploughed", "set": "Ground106", "tile": 4.5, "tint": (0.42, 0.34, 0.28), "rough": 0.6,
     "rows": ("x", 0.9, (0.16, 0.13, 0.10), 0.55), "furrow": 0.7, "wet": 0.3},
    {"name": "wheat", "set": "Ground106", "tile": 4.5, "tint": (0.52, 0.44, 0.35), "rough": 0.75,
     "rows": ("y", 0.45, (0.14, 0.20, 0.07), 0.55)},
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
    # Overcast (#222 review of #221: shadows read as hard sun): a weak sun with a very wide source, so shadows are only
    # soft darkening near what casts them; the sky light carries the scene.
    "sun_pitch": -40.0, "sun_yaw": 145.0, "sun_lux": 1.0, "sun_source_angle": 60.0,
    "sun_colour": (0.92, 0.95, 1.0),
    "sun_shadow_amount": 0.4,
    "sky_light_intensity": 2.6,
    "fog_density": 0.008, "fog_falloff": 0.15, "fog_inscatter": (0.50, 0.55, 0.62),
    "fog_start_cm": 2000.0, "volumetric_fog_extinction": 0.6,
    "cloud_layer_bottom_km": 1.2, "cloud_layer_height_km": 4.0,
    "exposure_bias": 0.0, "exposure_min_ev": -4.0, "exposure_max_ev": 16.0,
    "saturation": 0.82, "contrast": 1.04, "gain": (0.97, 0.99, 1.03), "vignette": 0.3, "bloom": 0.15,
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

    hard = g.add(6, g.add(6, g.add(6, road, track), urban), water)
    verge = g.mul(6, verge_p, g.sat(6, g.sub(6, 1.0, hard)))
    field_v = g.mul(6, field, g.sat(6, g.sub(6, 1.0, verge)))
    kind3 = g.mul(6, kind, 3.0)

    def field_kind(n):  # the field share, at kind n; nothing one kind away
        d = g.node(unreal.MaterialExpressionAbs, 6)
        g.link(g.sub(6, kind3, float(n)), "", d, "")
        return g.mul(6, field_v, g.sat(6, g.sub(6, 1.0, d)))

    raw = {
        "verge": verge, "fallow": field_kind(0), "stubble": field_kind(1), "ploughed": field_kind(2),
        "wheat": field_kind(3), "forest": forest, "marsh": marsh,
        "garden": g.mul(6, urban, garden_p), "paving": g.mul(6, urban, paving_p),
        "yard": g.mul(6, urban, g.sat(6, g.sub(6, g.sub(6, g.sub(6, 1.0, garden_p), paving_p), shoulder))),
        "shoulder": shoulder, "road": road, "track": track, "water": water,
    }
    others = None
    for k in ("verge", "forest", "marsh", "road", "track", "water", "shoulder"):
        others = raw[k] if others is None else g.add(6, others, raw[k])
    others = g.add(6, g.add(6, others, field), urban)
    raw["open"] = g.sat(6, g.sub(6, 1.0, others))

    # Per-layer colour, normal, roughness and a blend height (the colour's brightness).
    luma = g.const3(6, (0.3, 0.59, 0.11))
    coord = {"x": g.node(unreal.MaterialExpressionComponentMask, 6, r=True, g=False, b=False, a=False),
             "y": g.node(unreal.MaterialExpressionComponentMask, 6, r=False, g=True, b=False, a=False)}
    for m in coord.values():
        g.link(metres, "", m, "")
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
                axis, period, row_col, strength = rows
                cycles = g.mul(4, coord[axis], 1.0 / period)  # Sine/Cosine with period 1 take cycles
                sn = g.node(unreal.MaterialExpressionSine, 4, period=1.0)
                g.link(cycles, "", sn, "")
                stripe = g.sat(4, g.add(4, g.mul(4, sn, 1.6), 0.2))
                amount = g.mul(4, g.mul(4, stripe, strength), near_detail)
                col = g.lerp(3, col, g.const3(3, row_col), amount)
                tilt = layer.get("furrow")
                if tilt:
                    # Furrow slopes: tilt the normal across the rows by the ridge's slope (cos of the same phase).
                    cs = g.node(unreal.MaterialExpressionCosine, 4, period=1.0)
                    g.link(cycles, "", cs, "")
                    t = g.mul(4, g.mul(4, cs, tilt), near_detail)
                    across = g.const3(3, (1.0, 0.0, 0.0) if axis == "x" else (0.0, 1.0, 0.0))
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
    lifted = g.add(0, puddle_n, g.mul(0, wet, LOOK["puddle_wet_reach"]), "R")
    puddle = g.sat(0, g.mul(0, g.sub(0, lifted, LOOK["puddle_threshold"]), 10.0))
    puddle = g.mul(0, puddle, g.sat(0, g.mul(0, g.sub(0, wet, 0.25), 4.0)))  # only on mostly wet ground

    base = blend("col")
    # Broad brightness variation so no two stretches of ground look alike.
    vary = g.lerp(0, LOOK["macro_brightness"][0], LOOK["macro_brightness"][1], macro_b, alpha_out="R")
    base = g.mul(0, base, vary)
    base = g.lerp(0, base, g.mul(0, base, 0.35), puddle)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    nrm = g.lerp(0, blend("nrm"), g.const3(0, (0.0, 0.0, 1.0)), puddle)
    nrm_n = g.node(unreal.MaterialExpressionNormalize, 0)
    g.link(nrm, "", nrm_n, "")
    mel.connect_material_property(nrm_n, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(g.lerp(0, blend("rgh"), 0.3, puddle), "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = g.node(unreal.MaterialExpressionConstant, 0, r=LOOK["specular"])
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
    return unreal.EditorLevelLibrary.spawn_actor_from_class(
        cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))


def setp(obj, **props):
    for k, v in props.items():
        obj.set_editor_property(k, v)


def build_map():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    # Reuse the level if it exists (deleting a map asset from a commandlet fails), emptied of every actor.
    if eal.does_asset_exist(MAP_PATH):
        if not les.load_level(MAP_PATH):
            raise RuntimeError(f"cannot load {MAP_PATH}")
        actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        for actor in actors.get_all_level_actors():
            if not isinstance(actor, (unreal.WorldSettings, unreal.Brush)):
                actors.destroy_actor(actor)
    elif not les.new_level(MAP_PATH):
        raise RuntimeError(f"cannot create {MAP_PATH}")
    L = LOOK

    # Overcast: a dim sun behind cloud with a wide source angle (soft, short shadows); the sky does most of the work.
    sun = spawn(unreal.DirectionalLight, (0, 0, 50000), (0, L["sun_pitch"], L["sun_yaw"]))
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    setp(sc, intensity=L["sun_lux"], light_source_angle=L["sun_source_angle"], atmosphere_sun_light=True,
         light_color=unreal.Color(*[int(c * 255) for c in L["sun_colour"]], a=255),
         mobility=unreal.ComponentMobility.MOVABLE, cast_cloud_shadows=True)
    # Lighter shadows than a clear day: under cloud the sky fills them in.
    setp(sc, shadow_amount=L["sun_shadow_amount"])
    spawn(unreal.SkyAtmosphere)
    sky = spawn(unreal.SkyLight, (0, 0, 2000))
    skc = sky.get_component_by_class(unreal.SkyLightComponent)
    setp(skc, real_time_capture=True, mobility=unreal.ComponentMobility.MOVABLE, intensity=L["sky_light_intensity"])

    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(fc, fog_density=L["fog_density"], fog_height_falloff=L["fog_falloff"], start_distance=L["fog_start_cm"],
         fog_inscattering_luminance=unreal.LinearColor(*L["fog_inscatter"], 1.0),
         enable_volumetric_fog=True, volumetric_fog_extinction_scale=L["volumetric_fog_extinction"])

    clouds = spawn(unreal.VolumetricCloud)
    cc = clouds.get_component_by_class(unreal.VolumetricCloudComponent)
    setp(cc, layer_bottom_altitude=L["cloud_layer_bottom_km"], layer_height=L["cloud_layer_height_km"])

    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0))
    setp(ppv, unbound=True)
    s = ppv.get_editor_property("settings")
    overrides = {
        "auto_exposure_method": unreal.AutoExposureMethod.AEM_HISTOGRAM,
        "auto_exposure_bias": L["exposure_bias"],
        "auto_exposure_min_brightness": L["exposure_min_ev"],
        "auto_exposure_max_brightness": L["exposure_max_ev"],
        "color_saturation": unreal.Vector4(1, 1, 1, L["saturation"]),
        "color_contrast": unreal.Vector4(1, 1, 1, L["contrast"]),
        "color_gain": unreal.Vector4(*L["gain"], 1.0),
        "vignette_intensity": L["vignette"],
        "bloom_intensity": L["bloom"],
        "film_grain_intensity": 0.0,
        "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
        "reflection_method": unreal.ReflectionMethod.LUMEN,
    }
    for k, v in overrides.items():
        s.set_editor_property(k, v)
        s.set_editor_property("override_" + k, True)
    ppv.set_editor_property("settings", s)

    spawn(unreal.PlayerStart, (0, -20000, 200))
    if not les.save_current_level():
        raise RuntimeError(f"cannot save {MAP_PATH}")


build_terrain_material()
build_map()
print("CONTENTION battle map ready:", MAP_PATH)
