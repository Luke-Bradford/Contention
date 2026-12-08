"""Build the look-dev street (#462) by script (CLAUDE.md rule 5): one ruined street taken to the visual target
(docs/art/visual-target.md, shots 1 and 2) before any more breadth. Unreal only: not a sim map, no data/.

What this file builds so far (increments 1 and 2): the street's SHELL, its BACKDROP and SKY, and the overcast GRADE.
  shell   a 240 m street laid out like the concept frame: road, kerbed pavements, wet verges, a precast yard wall,
          and plain blockout volumes where the panel blocks and the corner house will stand. The volumes are
          placeholders: the building family, rubble, the burnt car, puddles, the soldier and the vehicle replace them in
          the next increments, each through the same reference-compare loop.
  backdrop  open fields, low hills and tree lines out to the horizon, in two layers of haze, so the far end of the
          street has depth behind it (the trees are the self-built bare trees of setup_dressing.py).
  sky     an overcast cloud deck on a dome, drawn in screen brightness from a self-made noise texture (SKY).
  grade   STREET_LOOK below: level_rig.OVERCAST with the changes that bring a screenshot's measured brightness,
          contrast, saturation and colour cast per zone to the concept's (tools/unreal/grade_compare.py).

Run headless from the repo root (CONTENTION_CC0 = the ambientCG folder that tools/assets/fetch_cc0.py fills):
  set CONTENTION_CC0=D:/Tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_street_map.py" -unattended
then shoot it with tools/unreal/run_street_shots.ps1.

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/Street/   CC0 ambientCG textures (CC0 1.0, ambientcg.com) and one world-aligned material per
                              surface (M_Street_<name>): top-projected for ground, triplanar for walls and volumes.
                              T_StreetClouds and M_Street_Sky: the cloud deck (self-made, no source but this file).
  /Game/Maps/Street           the shell, the backdrop and the graded lighting. The level belongs to this script:
                              every run removes all its actors and respawns them.

Positions are sim metres (x east, y north, as ContentionCoords): the street runs north along x = 0 from y = -60 to
y = 180; the cameras of run_street_shots.ps1 look north up it.
"""
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder: the lighting rig shared with the battle and look-dev levels)
import vfx_textures  # noqa: E402  (this folder: the pure-Python noise and PNG writer of the effect sprites)

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
STREET_DIR = "/Game/Environment/Street"
MAP_PATH = "/Game/Maps/Street"

# The grade. Each value was set against the concept frame by measurement (grade_compare.py), not by eye; the PR that
# changes one records the table before and after.
STREET_LOOK = {
    **level_rig.OVERCAST,
    # A heavier, lower sky than the farm map's: a faint sun (no cast shadows to speak of) under a flat sky light that
    # carries the scene. The sky light is this strong because its capture sees only the bare atmosphere: no cloud
    # layer (the sky is the dome below, SKY) and, past the fog cutoff, no fog. With the first increment's 3.5 the
    # scene sat under the rig's exposure floor (EV -4): the frame was two stops dark and the bias did nothing
    # (r.ExposureOffset 1.5 on that frame brought 25 of 32 metrics in), so the lights went up into the exposure range.
    "sun_lux": 0.6, "sun_shadow_amount": 0.25, "sun_colour": (0.90, 0.94, 1.0),
    "sky_light_intensity": 100.0,
    # The bare atmosphere is a blue sky: tinted back to the grey of a cloud deck.
    "sky_light_colour": (1.0, 0.91, 0.77),
    # No volumetric clouds; the atmosphere stays for the sky light, with its aerial perspective turned down (over the
    # dome's kilometres it painted everything white).
    "clouds": False, "aerial_perspective_scale": 0.05,
    # Haze that greys the far end of the street and lifts the blacks with distance: a thin deep layer.
    "fog_density": 0.003, "fog_falloff": 0.12, "fog_inscatter": (1.6, 2.0, 2.5), "fog_start_cm": 1500.0,
    # No fog on the dome itself (it is past the cutoff, and fades to the fog's colour at its horizon by its own
    # material): fogged like the ground, the deck's lowest ten degrees, all an oblique camera sees of it, were blank.
    "fog_cutoff_m": 6000.0,
    "exposure_bias": -1.0,
    "saturation": 0.62, "contrast": 1.0, "gain": (0.96, 1.0, 1.06), "vignette": 0.35, "bloom": 0.1,
    # Second fog layer: the first is a thin deep haze, this one a dense low mist that sits in the hollows and at the
    # feet of the tree lines, so each belt of the backdrop is a step paler than the one before it.
    "fog2_density": 0.004, "fog2_falloff": 0.5, "fog2_height_m": 0.0,
}

# The sky: an overcast cloud deck drawn on a dome, in SCREEN brightness (the material divides by the
# exposure), because under auto exposure a physical sky is several stops above a dark wet street and clips to white
# whatever the grade does. Colours are display-linear; `horizon` is what the deck fades to low down, where the fog
# takes over. Set by measurement against the concept's far zone (grade_compare.py).
SKY = {
    "radius_m": 8000.0,
    "dark": (0.19, 0.23, 0.31), "light": (0.52, 0.63, 0.82), "horizon": (0.44, 0.54, 0.70),
    "horizon_k": 14.0,     # how fast the deck gives way to the horizon colour with elevation (higher = lower band)
    "scale": (0.45, 0.12),  # texture repeats per unit of projected deck: cloud cells, and the large masses over them
}

# The backdrop: what stands between the street and the horizon, so the far zone has depth.
#   FIELD   open ground out to the dome; HILLS low wooded rises (flattened spheres: centre x, y, size x, y, height).
#   BELTS   tree lines (the bare trees of setup_dressing.py, self-built): from (x0, y0) to (x1, y1), depth, count,
#           size factor. Far belts are larger, so they read as masses through the haze. No pines: a tall trunk under
#           a round crown, alone on a skyline, read as a toy.
#   YARDS   bare trees and shrubs in the yards along the street: count inside the rectangle x0, y0, x1, y1.
FIELD_M = 16000.0
HILLS = [
    (-900, 1500, 1800, 900, 32), (700, 1900, 2200, 1000, 48), (200, 2900, 3200, 1300, 80),
    (1800, 800, 1200, 1700, 40), (-1900, 600, 1300, 1900, 35), (0, -1900, 2600, 900, 35),
]
BELTS = [
    (-320, 228, 320, 236, 30, 120, 1.0),
    (-560, 345, 560, 330, 45, 160, 1.2),
    (-900, 540, 900, 560, 60, 220, 1.4),
    (-1500, 900, 1500, 880, 90, 260, 1.8),
    (-185, -110, -200, 330, 22, 60, 1.0), (190, -110, 205, 330, 22, 60, 1.0),
    (-400, -150, -420, 540, 40, 70, 1.3), (410, -150, 425, 540, 40, 70, 1.3),
    (-420, -170, 420, -180, 30, 70, 1.1),
]
YARDS = [(-70, -55, -10, 175, 26), (10, -55, 80, 175, 26)]
# No oaks: theirs keep clumps of dry leaves, which read as blocks this close.
BARE_TREES = ["tree_birch_0", "tree_birch_1", "tree_birch_2", "tree_hornbeam_0", "tree_hornbeam_1", "tree_lime_0",
              "tree_lime_1", "tree_alder_0", "tree_willow_0"]
SHRUBS = ["shrub_0", "shrub_1", "shrub_2"]
DRESSING_MESHES = "/Game/Environment/Dressing/Meshes"

# Surfaces: ambientCG set, metres per repeat, tint (multiplies the scan's colour), lowest roughness (the scan's
# roughness spans this..1: lower = wetter), and how the texture is projected.
SURFACES = {
    "asphalt": {"set": "Asphalt031", "tile": 4.0, "tint": (0.78, 0.78, 0.80), "rough": 0.28, "triplanar": False},
    "pavement": {"set": "Concrete034", "tile": 3.0, "tint": (0.62, 0.62, 0.61), "rough": 0.45, "triplanar": True},
    "verge": {"set": "Ground110", "tile": 4.0, "tint": (1.0, 0.96, 0.88), "rough": 0.5, "triplanar": False},
    "panel": {"set": "Concrete047A", "tile": 3.0, "tint": (0.60, 0.59, 0.56), "rough": 0.7, "triplanar": True},
    "wall": {"set": "Concrete042A", "tile": 2.5, "tint": (0.55, 0.54, 0.52), "rough": 0.65, "triplanar": True},
    "plaster": {"set": "Plaster001", "tile": 3.0, "tint": (0.66, 0.60, 0.50), "rough": 0.8, "triplanar": True},
    "roof": {"set": "RoofingTiles012A", "tile": 2.0, "tint": (0.50, 0.30, 0.25), "rough": 0.6, "triplanar": True},
    # The backdrop: winter fields, and the same ground darker on the wooded hills (seen only through the haze).
    "field": {"set": "Grass004", "tile": 9.0, "tint": (0.62, 0.50, 0.40), "rough": 0.85, "triplanar": False},
    "hill": {"set": "Grass004", "tile": 14.0, "tint": (0.30, 0.31, 0.27), "rough": 0.9, "triplanar": False},
}

# The shell: (surface, centre x, centre y, size x, size y, height, base z), metres. Flat slabs sit a little proud of
# the verge so nothing z-fights.
ROAD_HALF = 4.5
PAVE = 2.5
KERB = 0.14
BOXES = [
    ("verge", 0, 60, 700, 700, 1.0, -1.0),
    ("asphalt", 0, 60, 2 * ROAD_HALF, 240, 1.03, -1.0),
    ("pavement", -(ROAD_HALF + PAVE / 2), 60, PAVE, 240, 1.0 + KERB, -1.0),
    ("pavement", ROAD_HALF + PAVE / 2, 60, PAVE, 240, 1.0 + KERB, -1.0),
    # Side street to the east at the far end (the concept's road bends away behind the corner house).
    ("asphalt", 40, 120, 80, 7, 1.03, -1.0),
    # Precast yard wall along the west pavement, with a gap where a panel has gone.
    ("wall", -8.2, 12, 0.18, 44, 2.3, 0.0),
    ("wall", -8.2, 62, 0.18, 44, 2.3, 0.0),
    # Blockouts (placeholders): the nine-storey panel block west of the street, a second one beyond the side street,
    # the three-storey corner house on the east side with its roof.
    ("panel", -42, 78, 46, 13, 27.0, 0.0),
    ("panel", 46, 168, 40, 13, 27.0, 0.0),
    ("plaster", 21, 24, 13, 26, 9.5, 0.0),
    ("roof", 21, 24, 14, 27, 0.4, 9.5),
]
# Stand-ins by BOXES index -> the asset id that will replace them (the asset manifest of the Blender pipeline names
# its assets the same; the roof goes with the house).
STAND_INS = {7: "panel_block_a", 8: "panel_block_b", 9: "corner_house", 10: "corner_house"}
for _i, _surface in ((7, "panel"), (8, "panel"), (9, "plaster"), (10, "roof")):
    if BOXES[_i][0] != _surface:
        raise SystemExit(f"STAND_INS is out of step with BOXES at {_i}")

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
WRAP = unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
_TEXTURES = {}


def texture_set(aid):
    """Import an ambientCG set's colour, normal and roughness maps once."""
    if aid in _TEXTURES:
        return _TEXTURES[aid]
    out = {}
    for key, suffix, kind in (("color", "Color", "color"), ("normal", "NormalDX", "normal"), ("rough", "Roughness", "mask")):
        source = f"{CC0}/{aid}/{aid}_2K-JPG_{suffix}.jpg"
        if not os.path.isfile(source):
            raise SystemExit(f"missing CC0 texture {source}: fetch the set with tools/assets/fetch_cc0.py")
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path = STREET_DIR
        task.destination_name = f"T_{aid}_{suffix}"
        task.automated = True
        task.replace_existing = True
        task.save = False
        assets.import_asset_tasks([task])
        tex = unreal.load_asset(f"{STREET_DIR}/T_{aid}_{suffix}")
        if tex is None:
            raise SystemExit(f"import of {source} made no texture at {STREET_DIR}/T_{aid}_{suffix}")
        if kind == "normal":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
        elif kind == "mask":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
        eal.save_loaded_asset(tex)
        out[key] = tex
    _TEXTURES[aid] = out
    return out


def build_surface(name, spec):
    """A world-aligned material: the texture is laid in metres from world position, so every box of a surface shares
    one continuous pattern whatever its size. Triplanar surfaces project along all three axes (walls, volumes)."""
    path = f"{STREET_DIR}/M_Street_{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset(f"M_Street_{name}", STREET_DIR, unreal.Material, unreal.MaterialFactoryNew())
    tex = texture_set(spec["set"])
    rows = {"y": 0}

    def node(cls, x, **props):
        e = mel.create_material_expression(mat, cls, x, rows["y"])
        rows["y"] += 150
        level_rig.setp(e, **props)
        return e

    def link(a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"M_Street_{name}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    wp = node(unreal.MaterialExpressionWorldPosition, -1500)
    scale = node(unreal.MaterialExpressionMultiply, -1300, const_b=0.01 / spec["tile"])
    link(wp, "", scale, "A")

    def plane(r, g, b):
        m = node(unreal.MaterialExpressionComponentMask, -1100, r=r, g=g, b=b, a=False)
        link(scale, "", m, "")
        return m

    def sample(key, uv):
        st = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
              "rough": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[key]
        s = node(unreal.MaterialExpressionTextureSample, -900, texture=tex[key], sampler_type=st, sampler_source=WRAP)
        link(uv, "", s, "UVs")
        return s

    top = plane(True, True, False)
    if spec["triplanar"]:
        # Weights from the surface normal: |n| sharpened, so each face takes the projection it faces.
        normal = node(unreal.MaterialExpressionVertexNormalWS, -1100)
        weights = node(unreal.MaterialExpressionCustom, -900, description="TriplanarWeights",
                       code="float3 w = pow(abs(N), 6.0); return w / max(w.x + w.y + w.z, 1e-4);",
                       output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", "N")
        weights.set_editor_property("inputs", [ci])
        link(normal, "", weights, "N")
        planes = {"B": top, "G": plane(True, False, True), "R": plane(False, True, True)}  # weight channel -> UV plane

        def blended(key, out=""):
            acc = None
            for channel, uv in planes.items():
                term = node(unreal.MaterialExpressionMultiply, -600)
                link(sample(key, uv), out, term, "A")
                mask = node(unreal.MaterialExpressionComponentMask, -750, r=channel == "R", g=channel == "G",
                            b=channel == "B", a=False)
                link(weights, "", mask, "")
                link(mask, "", term, "B")
                if acc is None:
                    acc = term
                else:
                    add = node(unreal.MaterialExpressionAdd, -450)
                    link(acc, "", add, "A")
                    link(term, "", add, "B")
                    acc = add
            return acc

        colour = blended("color")
        rough_tex, rough_out = blended("rough", "R"), ""
    else:
        colour = sample("color", top)
        rough_tex, rough_out = sample("rough", top), "R"
        mel.connect_material_property(sample("normal", top), "", unreal.MaterialProperty.MP_NORMAL)

    tint = node(unreal.MaterialExpressionConstant3Vector, -450, constant=unreal.LinearColor(*spec["tint"], 1.0))
    base = node(unreal.MaterialExpressionMultiply, -300)
    link(colour, "", base, "A")
    link(tint, "", base, "B")
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(unreal.MaterialExpressionLinearInterpolate, -300, const_a=spec["rough"], const_b=1.0)
    link(rough_tex, rough_out, rough, "Alpha")
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_map(materials, sky):
    level_rig.open_empty_level(MAP_PATH)
    level_rig.spawn_lighting(STREET_LOOK)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")  # 1 m, with collision: the camera rides the ground by a trace
    if cube is None:
        raise SystemExit("cannot load /Engine/BasicShapes/Cube")
    for i, (surface, cx, cy, sx, sy, height, base) in enumerate(BOXES):
        # Sim metres to world centimetres: north is -Y (ContentionCoords).
        actor = level_rig.spawn(unreal.StaticMeshActor, (cx * 100.0, -cy * 100.0, (base + height / 2.0) * 100.0))
        actor.set_actor_label(f"StandIn_{STAND_INS[i]}_{i}" if i in STAND_INS else f"Street_{surface}_{i}")
        if i in STAND_INS:
            actor.tags = [unreal.Name("StandIn"), unreal.Name(STAND_INS[i])]
        smc = actor.static_mesh_component
        smc.set_static_mesh(cube)
        smc.set_material(0, materials[surface])
        actor.set_actor_scale3d(unreal.Vector(sx, sy, height))
    build_backdrop(materials, sky)
    level_rig.spawn(unreal.PlayerStart, (0, 0, 200))
    level_rig.save_level(MAP_PATH)


def build_cloud_texture():
    """The cloud deck's texture, self-made: tiling warped noise (grey: 0 = a cloud's dark belly, 1 = a thin bright
    patch), written to Saved/Street and imported."""
    size = 512
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Street")
    os.makedirs(folder, exist_ok=True)
    source = os.path.abspath(os.path.join(folder, "T_StreetClouds.png"))
    rgba = []
    for y in range(size):
        v = y / size
        for x in range(size):
            u = x / size
            # Warp the lookup by two more noise fields: long soft rolls instead of round blobs. Every term has
            # period 1, so the result still tiles.
            wu = u + 0.22 * (vfx_textures.fbm(u, v, 11, 3, 2) - 0.5)
            wv = v + 0.22 * (vfx_textures.fbm(u, v, 23, 3, 2) - 0.5)
            n = vfx_textures.fbm(wu, wv, 5, 6, 3)
            g = vfx_textures.smooth(0.25, 0.75, n)
            rgba.extend((g, g, g, 1.0))
    vfx_textures.write_png(source, size, size, rgba)
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=source, destination_path=STREET_DIR, destination_name="T_StreetClouds",
                   automated=True, replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    tex = unreal.load_asset(f"{STREET_DIR}/T_StreetClouds")
    if tex is None:
        raise SystemExit(f"import of {source} made no texture")
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    eal.save_loaded_asset(tex)
    return tex


def build_sky():
    """M_Street_Sky: the overcast deck, unlit, seen from inside the dome. The deck is a flat layer looked at along the
    view direction (direction.xy / height), so cloud cells shrink and crowd toward the horizon as a real layer's do;
    low down it fades to the horizon colour. Emissive is multiplied by the inverse of the eye adaptation: the SKY
    colours are screen brightness, whatever the exposure. Not a sky material (is_sky): the sky light's capture must
    keep seeing the atmosphere, not this dome."""
    path = f"{STREET_DIR}/M_Street_Sky"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_Street_Sky", STREET_DIR, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    view = mel.create_material_expression(mat, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    tex = mel.create_material_expression(mat, unreal.MaterialExpressionTextureObject, -900, 200)
    tex.set_editor_property("texture", build_cloud_texture())

    def vec(c):
        return "float3(%.4f, %.4f, %.4f)" % tuple(c)

    deck = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -600, 0)
    inputs = []
    for name in ("V", "Tex"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    level_rig.setp(deck, description="OvercastDeck", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                   inputs=inputs, code=(
                       "float3 d = normalize(-V);\n"  # V points from the pixel to the camera
                       "float up = max(d.z, 0.0);\n"
                       "float2 uv = d.xy / (up + 0.10);\n"
                       f"float a = Texture2DSample(Tex, TexSampler, uv * {SKY['scale'][0]:.4f}"
                       " + float2(0.13, 0.37)).r;\n"
                       f"float b = Texture2DSample(Tex, TexSampler, uv * {SKY['scale'][1]:.4f}).r;\n"
                       "float c = saturate(a * 0.55 + b * 0.75 - 0.15);\n"
                       f"float3 cloud = lerp({vec(SKY['dark'])}, {vec(SKY['light'])}, c);\n"
                       f"return lerp(cloud, {vec(SKY['horizon'])}, exp(-up * {SKY['horizon_k']:.3f}));"))
    for a, b, inp in ((view, deck, "V"), (tex, deck, "Tex")):
        if not mel.connect_material_expressions(a, "", b, inp):
            raise RuntimeError(f"M_Street_Sky: cannot connect {a.get_name()} -> OvercastDeck.{inp}")
    inverse = mel.create_material_expression(mat, unreal.MaterialExpressionEyeAdaptationInverse, -600, 300)
    out = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 100)
    if not (mel.connect_material_expressions(deck, "", out, "A")
            and mel.connect_material_expressions(inverse, "", out, "B")):
        raise RuntimeError("M_Street_Sky: cannot connect the emissive")
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def dressing_mesh(name):
    mesh = unreal.load_asset(f"{DRESSING_MESHES}/SM_{name}")
    if mesh is None:
        raise SystemExit(f"missing {DRESSING_MESHES}/SM_{name}: build the dressing set first "
                         "(tools/unreal/dressing_meshes.py in Blender, then setup_dressing.py)")
    return mesh


def build_backdrop(materials, sky):
    """Everything behind the street: the sky dome, open fields, low wooded hills and the tree lines. No collision
    (the camera rides the street's ground, and nothing walks here), and no part in the sim."""
    rng = random.Random(462)  # a fixed seed: the same trees in the same places every build

    def place(mesh, label, x, y, z, scale, yaw=0.0, material=None, shadow=True):
        actor = level_rig.spawn(unreal.StaticMeshActor, (x * 100.0, -y * 100.0, z * 100.0), (0, 0, yaw))
        actor.set_actor_label(label)
        smc = actor.static_mesh_component
        smc.set_static_mesh(mesh)
        if material is not None:
            smc.set_material(0, material)
        # The profile, not set_collision_enabled alone: the camera finds the ground by a trace, and a dome that still
        # answered it put the camera on top of the sky.
        smc.set_collision_profile_name("NoCollision")
        level_rig.setp(smc, cast_shadow=shadow)
        actor.set_actor_scale3d(scale if isinstance(scale, unreal.Vector) else unreal.Vector(scale, scale, scale))
        return actor

    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")  # 1 m across
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    if sphere is None or cube is None:
        raise SystemExit("cannot load the engine's basic shapes")
    dome = place(sphere, "Street_Sky", 0, 0, 0, 2.0 * SKY["radius_m"], material=sky, shadow=False)
    # The dome is a picture, not a light: keep it out of Lumen and the distance fields.
    level_rig.setp(dome.static_mesh_component, affect_dynamic_indirect_lighting=False,
                   affect_distance_field_lighting=False, visible_in_ray_tracing=False)
    place(cube, "Street_field", 0, 60, -1.03, unreal.Vector(FIELD_M, FIELD_M, 2.0), material=materials["field"],
          shadow=False)
    for i, (cx, cy, sx, sy, height) in enumerate(HILLS):
        place(sphere, f"Street_hill_{i}", cx, cy, 0, unreal.Vector(sx, sy, 2.0 * height), material=materials["hill"])

    bare = [dressing_mesh(n) for n in BARE_TREES]
    shrubs = [dressing_mesh(n) for n in SHRUBS]
    count = 0
    for b, (x0, y0, x1, y1, depth, n, size) in enumerate(BELTS):
        for _ in range(n):
            t = rng.random()
            x = x0 + (x1 - x0) * t + rng.uniform(-depth, depth) * 0.5
            y = y0 + (y1 - y0) * t + rng.uniform(-depth, depth) * 0.5
            place(rng.choice(bare), f"Street_belt{b}_{count}", x, y, 0, size * rng.uniform(0.8, 1.25),
                  rng.uniform(0, 360), shadow=size <= 1.2)  # far belts sit in the haze: their shadows would cost and show nothing
            count += 1

    def clear(x, y):
        """A yard position that is off the road, the pavements and the side street, and outside every volume."""
        if abs(x) < ROAD_HALF + PAVE + 2.0 or (x > 0 and abs(y - 120) < 7.0):
            return False
        for _surface, cx, cy, sx, sy, _h, _base in BOXES[2:]:
            if abs(x - cx) < sx / 2 + 3.0 and abs(y - cy) < sy / 2 + 3.0:
                return False
        return True

    for x0, y0, x1, y1, n in YARDS:
        placed = 0
        for _ in range(n * 20):  # rejection sampling with a bound: a yard that is all building takes what fits
            if placed == n:
                break
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not clear(x, y):
                continue
            # Street trees are old and tall beside nine storeys: up to half as high again as the field trees.
            place(rng.choice(bare), f"Street_yard_tree_{count}", x, y, 0, rng.uniform(1.0, 1.6), rng.uniform(0, 360))
            for _s in range(2):
                sx, sy = x + rng.uniform(-6, 6), y + rng.uniform(-6, 6)
                if clear(sx, sy):
                    place(rng.choice(shrubs), f"Street_yard_shrub_{count}", sx, sy, 0, rng.uniform(0.8, 1.3),
                          rng.uniform(0, 360))
            placed += 1
            count += 1
    print(f"CONTENTION street backdrop: {len(HILLS)} hills, {count} trees")


build_map({name: build_surface(name, spec) for name, spec in SURFACES.items()}, build_sky())
print("CONTENTION street map ready:", MAP_PATH)
