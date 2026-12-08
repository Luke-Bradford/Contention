"""Build the look-dev street (#462) by script (CLAUDE.md rule 5): one ruined street taken to the visual target
(docs/art/visual-target.md, shots 1 and 2) before any more breadth. Unreal only: not a sim map, no data/.

Increment 1 (this file as it stands): the street's SHELL and its overcast GRADE.
  shell   a 240 m street laid out like the concept frame: road, kerbed pavements, wet verges, a precast yard wall,
          and plain blockout volumes where the panel blocks and the corner house will stand. The volumes are
          placeholders: the building family, rubble, the burnt car, puddles, the soldier and the vehicle replace them in
          the next increments, each through the same reference-compare loop.
  grade   STREET_LOOK below: level_rig.OVERCAST with the changes that bring a screenshot's measured brightness,
          contrast, saturation and colour cast per zone to the concept's (tools/unreal/grade_compare.py).

Run headless from the repo root (CONTENTION_CC0 = the ambientCG folder that tools/assets/fetch_cc0.py fills):
  set CONTENTION_CC0=D:/Tools/cc0/ambientcg
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_street_map.py" -unattended
then shoot it with tools/unreal/run_street_shots.ps1.

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/Street/   CC0 ambientCG textures (CC0 1.0, ambientcg.com) and one world-aligned material per
                              surface (M_Street_<name>): top-projected for ground, triplanar for walls and volumes.
  /Game/Maps/Street           the shell and the graded lighting. The level belongs to this script: every run removes
                              all its actors and respawns them.

Positions are sim metres (x east, y north, as ContentionCoords): the street runs north along x = 0 from y = -60 to
y = 180; the cameras of run_street_shots.ps1 look north up it.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder: the lighting rig shared with the battle and look-dev levels)

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
STREET_DIR = "/Game/Environment/Street"
MAP_PATH = "/Game/Maps/Street"

# The grade. Each value was set against the concept frame by measurement (grade_compare.py), not by eye; the PR that
# changes one records the table before and after.
STREET_LOOK = {
    **level_rig.OVERCAST,
    # A heavier, lower sky than the farm map's: almost no sun, a flat grey sky light.
    "sun_lux": 0.2, "sun_shadow_amount": 0.25, "sun_colour": (0.90, 0.94, 1.0),
    "sky_light_intensity": 3.5,
    # Haze that greys the far end of the street and lifts the blacks with distance.
    "fog_density": 0.005, "fog_falloff": 0.12, "fog_inscatter": (0.40, 0.46, 0.56), "fog_start_cm": 1500.0,
    "exposure_bias": -1.0,
    "saturation": 0.62, "contrast": 1.0, "gain": (0.96, 1.0, 1.06), "vignette": 0.35, "bloom": 0.1,
}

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


def build_map(materials):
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
    level_rig.spawn(unreal.PlayerStart, (0, 0, 200))
    level_rig.save_level(MAP_PATH)


build_map({name: build_surface(name, spec) for name, spec in SURFACES.items()})
print("CONTENTION street map ready:", MAP_PATH)
