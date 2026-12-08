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

# Terrain layers, one per sim terrain class (simcore/grid.h TerrainClass). "weight" names the vertex stream holding the
# class's share (see the module doc); open takes whatever the others leave. tile = metres per texture repeat; tint
# multiplies the CC0 colour toward an overcast Central European palette; rough = the lowest roughness (the texture
# spans rough..1), so damp grass never turns into a mirror at grazing angles.
LAYERS = [
    {"name": "open", "set": "Grass004", "tile": 3.0, "tint": (0.62, 0.62, 0.46), "rough": 0.8, "weight": None},
    {"name": "field", "set": "Ground106", "tile": 4.5, "tint": (0.62, 0.55, 0.48), "rough": 0.75, "weight": ("vc", "R")},
    # Wet leaf litter and needles under the trees (#222, dressing.json woods -> leaf_litter).
    {"name": "forest", "set": "ScatteredLeaves009", "tile": 3.0, "tint": (0.30, 0.28, 0.26), "rough": 0.8,
     "weight": ("vc", "G")},
    {"name": "marsh", "set": "Ground109", "tile": 4.0, "tint": (0.36, 0.40, 0.30), "rough": 0.35, "weight": ("vc", "B")},
    {"name": "urban", "set": "Concrete047A", "tile": 4.0, "tint": (0.62, 0.60, 0.56), "rough": 0.65, "weight": ("vc", "A")},
    {"name": "road", "set": "Road012A", "tile": 6.0, "tint": (0.85, 0.85, 0.85), "rough": 0.6, "weight": ("uv0", "R")},
    {"name": "track", "set": "Ground112", "tile": 3.0, "tint": (0.60, 0.54, 0.47), "rough": 0.75, "weight": ("uv0", "G")},
    {"name": "water", "set": None, "colour": (0.015, 0.02, 0.02), "rough": 0.06, "weight": ("uv1", "R")},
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

    def uv(tile_m):
        return g.mul(9, metres, 1.0 / tile_m)

    # Large-scale variation masks.
    macro_tex = texture_set(MACRO_SET)["height"]
    macro_a = g.sample(8, macro_tex, uv(LOOK["macro_tiles_m"][0]), "mask")
    macro_b = g.sample(8, macro_tex, uv(LOOK["macro_tiles_m"][1]), "mask")

    # Vertex streams with the class shares.
    vc = g.node(unreal.MaterialExpressionVertexColor, 8)
    tc0 = g.node(unreal.MaterialExpressionTextureCoordinate, 8, coordinate_index=0)
    tc1 = g.node(unreal.MaterialExpressionTextureCoordinate, 8, coordinate_index=1)
    streams = {"vc": vc, "uv0": tc0, "uv1": tc1}

    # Raw weights; open = 1 - the rest.
    raw = {}
    others = None
    for layer in LAYERS:
        if layer["weight"] is None:
            continue
        src, ch = layer["weight"]
        if src == "vc":
            # VertexColor's default output is RGB only: take the channel's own output (a pass-through add).
            mask = g.add(7, vc, 0.0, a_out=ch)
        else:
            mask = g.node(unreal.MaterialExpressionComponentMask, 7, r=ch == "R", g=ch == "G", b=False, a=False)
            g.link(streams[src], "", mask, "")
        raw[layer["name"]] = mask
        others = mask if others is None else g.add(7, others, mask)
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
            t = texture_set(layer["set"])
            near_uv = uv(layer["tile"])
            near = g.sample(5, t["color"], near_uv)
            far = g.sample(5, t["color"], uv(layer["tile"] * LOOK["far_tile_scale"]))
            col = g.lerp(4, near, far, 0.5)
            if name == "open":
                # Worn, dry patches where the large mask peaks.
                dry_t = texture_set(DRY_SET)
                dry = g.sample(5, dry_t["color"], uv(4.0))
                patch = g.sat(4, g.mul(4, g.sub(4, macro_a, LOOK["dry_patch_threshold"], "R"), LOOK["dry_patch_gain"]))
                col = g.lerp(4, col, dry, patch)
            col = g.mul(3, col, g.const3(3, layer["tint"]))
            nrm = g.sample(5, t["normal"], near_uv, "normal")
            rgh = g.lerp(4, layer["rough"], 1.0, g.sample(5, t["rough"], near_uv, "mask"), alpha_out="R")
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

    base = blend("col")
    # Broad brightness variation so no two stretches of ground look alike.
    vary = g.lerp(0, LOOK["macro_brightness"][0], LOOK["macro_brightness"][1], macro_b, alpha_out="R")
    base = g.mul(0, base, vary)
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    nrm = blend("nrm")
    nrm_n = g.node(unreal.MaterialExpressionNormalize, 0)
    g.link(nrm, "", nrm_n, "")
    mel.connect_material_property(nrm_n, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(blend("rgh"), "", unreal.MaterialProperty.MP_ROUGHNESS)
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
