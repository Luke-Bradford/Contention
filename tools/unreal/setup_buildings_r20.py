"""Import map 01's 11 buildings from Codex run 20 (#683) for AContentionMapView to draw at the intact state.

Run headless from the repo root, in the background (it imports 11 meshes with three LODs and 35 textures; a tool timeout
would kill the editor, review-lessons 21):
  set CONTENTION_BUILDINGS_R20=D:/build/assets-r20-map01-buildings   (the folder with manifest.json; this is the default)
  set CONTENTION_BUILDINGS_FORCE=1     (optional: import meshes and textures that already exist again)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/setup_buildings_r20.py"

Writes under /Game/Environment/Buildings/ (Content/ lives in Perforce, never git). A re-run keeps the meshes and textures
that exist (FORCE re-imports them in place) and rebuilds the master material and the instances, so nothing is duplicated:
  Meshes/SM_<id>          LOD0 of the run (Nanite on) with its lod1 and lod2 files as LOD 1 and 2 (the conventional fallback
                          chain). The pivot is the footprint's area centroid at ground level, the yaw is baked.
  Textures/T_B_<set>_<BC|N|ORM>   the eight shared sets (BC sRGB, N normal map with green flipped, ORM linear masks)
  Textures/T_B_<id>_Ageing        the building's ageing mask: linear, clamp, UV1 (R dirt and runoff, G moss, B repairs)
  Materials/M_Building    the opaque master (UNREAL.md "Master material": shared base x vertex tint, dirt, moss, repairs,
                          Wetness); parameters BC, N, ORM, Ageing, Tint, Wetness
  Materials/MI_B_<id>_<set>  one instance per building and shared set, set on the mesh slot of that set's name
The GLBs are first rewritten without their texture references (ruin_kit.strip_glb) into CONTENTION_BUILDINGS_STAGE (default D:/build/683/glb), so the importer
makes no textures or materials of its own. A mesh whose imported size differs from the file's by more than 5 cm (axes
compared sorted) stops the run.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_r20  # noqa: E402  (this folder: pure rules and tests)
import level_rig  # noqa: E402  (this folder)
import ruin_kit  # noqa: E402  (this folder: strip_glb)

SOURCE = os.environ.get("CONTENTION_BUILDINGS_R20", "D:/build/assets-r20-map01-buildings")
FORCE = os.environ.get("CONTENTION_BUILDINGS_FORCE", "0") == "1"
STAGE = os.environ.get("CONTENTION_BUILDINGS_STAGE", "D:/build/683/glb")   # the image-free GLB copies
ROOT = "/Game/Environment/Buildings"
DIRT_COLOUR = (0.46, 0.37, 0.30)     # UNREAL.md steps 1-3, linear
MOSS_COLOUR = (0.047, 0.070, 0.025)
DIRT_GAIN, MOSS_GAIN, REPAIR_GAIN = 0.79, 0.78, 0.29
WET_DARKEN, WET_ROUGHNESS = 0.18, 0.33
# #692: roofs read as blur when the ageing mask (one 2K UV1 island per roof) carries their stains. On the roof sets the master swaps
# it, by RoofDetail, for building_weather.py's tiling weathering in world XY (WeatherTile, one repeat every
# building_r20.WEATHER_REPEAT_M metres), and ClayTile's tile courses get one tone per tile (TileTone on UV0, ToneAmount).
WEATHER_DIR = os.environ.get("CONTENTION_BUILDINGS_WEATHER", "D:/build/692/tex")   # python building_weather.py <dir> writes them
ROOF_DETAIL = {"ClayTile": (0.8, 1.0), "ProfileSheet": (0.5, 0.0)}   # set -> (RoofDetail, ToneAmount)
ROOF_DARKEN, ROOF_MOSS_GAIN, TONE_LOW, TONE_SPAN, GRAIN_LOW, GRAIN_SPAN = 0.38, 0.22, 0.68, 0.6, 0.88, 0.24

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


def texture(rel, name, kind):
    path = f"{ROOT}/Textures/{name}"
    if eal.does_asset_exist(path) and not FORCE:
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
    uv0 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
    world = g.node(unreal.MaterialExpressionWorldPosition)
    world_xy = g.node(unreal.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False)
    g.link(world, "", world_xy, "")
    world_uv = g.node(unreal.MaterialExpressionMultiply, const_b=1.0 / (building_r20.WEATHER_REPEAT_M * 100.0))
    g.link(world_xy, "", world_uv, "A")
    weather = g.node(TS, parameter_name="WeatherTile", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["WeatherTile"])
    g.link(world_uv, "", weather, "UVs")
    tone = g.node(TS, parameter_name="TileTone", sampler_type=SAMPLERS.SAMPLERTYPE_MASKS, texture=defaults["TileTone"])
    g.link(uv0, "", tone, "UVs")
    roof = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="RoofDetail", default_value=0.0)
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

    def g_mul(weather_node, alpha):
        m = g.node(unreal.MaterialExpressionMultiply, x=-450)
        g.link(weather_node, "R", m, "A")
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
    g.link(scaled(weather, "B", GRAIN_SPAN), "", grain_f, "A")
    grain_mix = lerp(ones_s, "", grain_f, "", roof, "")
    # Roof stains darken the roof's own colour (a pale brown film on slate reads as a pale cloud), by the weathering's R.
    stain = g.node(unreal.MaterialExpressionOneMinus, x=-450)
    g.link(scaled(g_mul(weather, roof), "", ROOF_DARKEN), "", stain, "")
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
    dirt_w = lerp(scaled(ageing, "R", DIRT_GAIN), "", zero_s, "", roof, "")
    moss_w = lerp(scaled(ageing, "G", MOSS_GAIN), "", scaled(weather, "G", ROOF_MOSS_GAIN), "", roof, "")
    dirty = lerp(tinted2, "", dirt_colour, "", dirt_w, "")
    mossy = lerp(dirty, "", moss_colour, "", moss_w, "")
    repair = lerp(ones, "", tint, "", scaled(ageing, "B", REPAIR_GAIN), "")
    mended = g.node(unreal.MaterialExpressionMultiply, x=-250)
    g.link(mossy, "", mended, "A")
    g.link(repair, "", mended, "B")
    # Wetness x runoff (ageing R): the wet weight of a porous, stained surface.
    weight = g.node(unreal.MaterialExpressionMultiply, x=-450)
    g.link(wet, "", weight, "A")
    g.link(ageing, "R", weight, "B")
    darken = g.node(unreal.MaterialExpressionOneMinus, x=-300)
    g.link(scaled(weight, "", WET_DARKEN), "", darken, "")
    wetted = g.node(unreal.MaterialExpressionMultiply, x=-150)
    g.link(mended, "", wetted, "A")
    g.link(darken, "", wetted, "B")
    wet_rough = g.node(unreal.MaterialExpressionConstant, r=WET_ROUGHNESS)
    rough = lerp(orm, "G", wet_rough, "", weight, "")
    mel.connect_material_property(wetted, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)
    return mat


def build_instance(master, bid, set_name, shared, ageing):
    mi = new_asset(f"{ROOT}/Materials", f"MI_B_{bid}_{set_name}", unreal.MaterialInstanceConstant,
                   unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    for key, tex in (("BC", shared[set_name]["BC"]), ("N", shared[set_name]["N"]), ("ORM", shared[set_name]["ORM"]),
                     ("Ageing", ageing)):
        mel.set_material_instance_texture_parameter_value(mi, key, tex)
    detail, tone_amount = ROOF_DETAIL.get(set_name, (0.0, 0.0))
    mel.set_material_instance_scalar_parameter_value(mi, "RoofDetail", detail)
    mel.set_material_instance_scalar_parameter_value(mi, "ToneAmount", tone_amount)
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


def import_building(b, instances):
    bid = b["id"]
    path = mesh_path(bid)
    if eal.does_asset_exist(path) and not FORCE:
        mesh = unreal.load_asset(path)
        set_slots(mesh, bid, instances)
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
    shared = {}
    for name, spec in manifest["shared_texture_sets"].items():
        files = spec["files"]
        shared[name] = {"BC": texture(files["base_color"], f"T_B_{name}_BC", "colour"),
                        "N": texture(files["normal"], f"T_B_{name}_N", "normal"),
                        "ORM": texture(files["orm"], f"T_B_{name}_ORM", "mask")}
    first = manifest["buildings"][0]["id"]
    weather_tex = {"WeatherTile": texture(os.path.join(WEATHER_DIR, "B_Weather.png"), "T_B_WeatherTile", "mask"),
                   "TileTone": texture(os.path.join(WEATHER_DIR, "B_TileTone.png"), "T_B_TileTone", "mask")}
    master = build_master({**shared["LimeRender"], **weather_tex, "Ageing": texture(manifest["buildings"][0]["ageing_mask"]["file"], f"T_B_{first}_Ageing", "ageing")})
    done = kept = 0
    for b in manifest["buildings"]:
        ageing = texture(b["ageing_mask"]["file"], f"T_B_{b['id']}_Ageing", "ageing")
        instances = {s: build_instance(master, b["id"], s, shared, ageing) for s in building_r20.SETS}
        if import_building(b, instances):
            done += 1
        else:
            kept += 1
        log(f"{b['id']} ready ({done} imported, {kept} kept)")
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log(f"done: {done} meshes imported, {kept} already there; master and {len(manifest['buildings']) * len(building_r20.SETS)} instances rebuilt")


main()
