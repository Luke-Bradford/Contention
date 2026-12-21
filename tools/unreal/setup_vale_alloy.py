"""Codex's Alloy west-lane trial for the live game (#1284; tools/art/court/ALLOY.md). Run headless from the worktree root, under the
editor lock (Saved/Court/Editor.lock), after tools/unreal/import_vale_ground.py (it reads that script's ground textures):
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_vale_alloy.py"

Codex's private deliveries are read from the main checkout's Saved/Court (git's common dir, so a lane worktree reads the shared one;
CONTENTION_COURT overrides the folder), each checked before anything is written:
  Alloy916Kit/lane.bin   the 12.5 cm lane profile: its size and alloy_grade.PIN (vale_alloy_rules.check_profile)
  Gun916Kit/Ruts.png     the Gun lane survey (Codex's LaneMask): Ruts.png and ruts.json against tools/art/court/gun_release.json,
                         ruts.json's own image hash and its map against data/maps/brodek_vale/map.json (gun_observe.verify's checks)
  Till916Kit/detail-*    the Till field's detail (Codex's RootMask, "growth"): its file and hash against tools/art/court/till_release.json
                         and that release's map against the map
It writes, and changes nothing else (M_ValeGround, the default maps and M_Vehicle_adc stay as they are):
  Content/Environment/Vale/alloy_lane.bin        the profile for the game (vale_alloy_rules.bake: no parked belt, the crown eased
                                                  for a moving pass); ContentionAlloy reads it
  /Game/Environment/Vale/T_WestLane_<sha16>      the Gun survey, T_Till_detail_<sha16> the Till detail (linear, uncompressed, as
                                                  Codex's studies import them)
  /Game/Environment/Vale/M_ValeGround_Alloy      M_ValeGround's graph (import_vale_ground.build_material) with Codex's passes in his
                                                  study's order: the Gun lane (gun_light.RUTS, HEIGHT; LaneArea, LaneAmount), then the
                                                  Alloy surface on the Till detail (alloy_surface, PARKED with Press 0; reed_study.RELIEF;
                                                  RootArea, RootAmount), with Strip, Codex's vertex paint, read from the strip texture
                                                  the game makes from the profile (AlloyStrip, AlloyArea); the track pass last
  /Game/Units/Vehicles/Run13/M_Vehicle_adc_Alloy  M_Vehicle_adc with Codex's ADC paint (alloy_material: COAT on gun_material.WEAR's
                                                  height and grit, NORMAL and ROUGH on the paint tiles); OnTurret 1 on a turret
The game turns the trial on with Contention.Alloy (ContentionMapViewAlloy.cpp, ContentionBattleViewAlloy.cpp).
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_vale_ground as ground  # noqa: E402
import vale_alloy_rules as rules  # noqa: E402

mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
prop = unreal.MaterialProperty
TRIAL = "M_ValeGround_Alloy"
PAINT_FROM = "/Game/Units/Vehicles/Run13/M_Vehicle_adc"
PAINT_TO = "/Game/Units/Vehicles/Run13/M_Vehicle_adc_Alloy"


def court():
    """The deliveries' folder: CONTENTION_COURT, or Saved/Court in the main checkout. Called from run(), not at import."""
    if os.environ.get("CONTENTION_COURT"):
        return Path(os.environ["CONTENTION_COURT"])
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=Path(__file__).resolve().parent,
                             capture_output=True, text=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        raise ValueError(f"cannot find the main checkout ({e}); set CONTENTION_COURT") from e
    common = out.stdout.strip()
    folder = Path(common).parent / "Saved/Court" if common and Path(common).is_absolute() else None
    if folder is None or not folder.is_dir():
        raise ValueError(f"git's common dir {common!r} gives no Saved/Court; set CONTENTION_COURT")
    return folder


def court_module(name):
    """A plain Codex module (no unreal import: alloy_surface, alloy_inputs) from its own folder, as a private module."""
    path = rules.COURT / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"contention_{name}", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def map_digests():
    lf = ground.MAP.read_bytes().replace(b"\r\n", b"\n")
    return {sha(lf), sha(lf.replace(b"\n", b"\r\n"))}


def write_profile(kits):
    raw = (kits / "Alloy916Kit" / "lane.bin").read_bytes()
    rules.check_profile(raw)
    baked = rules.bake(raw)
    out = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / rules.CONTENT_FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(baked)
    print("CONTENTION vale alloy: profile", sha(raw)[:12], "baked", sha(baked)[:12], len(baked), "bytes to", out)


def import_detail(path, name):
    """A data map as Codex's studies import theirs (till_study.load_maps): linear, uncompressed, never streamed."""
    tex = ground.import_texture(path, name, "mask")
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", True)
    tex.modify(True)
    if not eal.save_loaded_asset(tex, False):
        raise RuntimeError(f"cannot save {name}")
    return tex


def gun_ruts(kits):
    folder = kits / "Gun916Kit"
    expected = json.loads((rules.COURT / "gun_release.json").read_bytes())
    image, record = (folder / "Ruts.png").read_bytes(), (folder / "ruts.json").read_bytes()
    digest = sha(image)
    if {"ruts.json": sha(record), "Ruts.png": digest} != expected:
        raise ValueError(f"{folder}: Ruts.png or ruts.json is not the reviewed release (gun_release.json)")
    data = json.loads(record)
    if digest != data["sha256"] or data["map_sha256"] not in map_digests():
        raise ValueError(f"{folder}/ruts.json: another image or another map")
    return import_detail(folder / "Ruts.png", "T_WestLane_" + digest[:16])


def till_detail(kits):
    folder = kits / "Till916Kit"
    release = json.loads((rules.COURT / "till_release.json").read_bytes())
    rec = release["detail"]
    if Path(rec["file"]).name != rec["file"]:
        raise ValueError(f"till_release.json names {rec['file']!r}: a bare file name is expected")
    path = folder / rec["file"]
    if sha(path.read_bytes()) != rec["sha256"]:
        raise ValueError(f"{path}: not the reviewed Till detail (till_release.json)")
    if release["ground"]["map_sha256"] not in map_digests():
        raise ValueError("till_release.json was made for another map")
    return import_detail(path, "T_Till_detail_" + rec["sha256"][:16])


def asset(path, cls):
    found = unreal.load_asset(path)
    if not isinstance(found, cls):
        raise ValueError(f"{path} is missing: run tools/unreal/import_vale_ground.py first")
    return found


def reachable(mat):
    """Every expression feeding the material's outputs."""
    todo = [mel.get_material_property_input_node(mat, p) for p in (prop.MP_BASE_COLOR, prop.MP_ROUGHNESS, prop.MP_NORMAL)]
    seen, out = set(), []
    while todo:
        expr = todo.pop()
        if not expr or expr.get_name() in seen:
            continue
        seen.add(expr.get_name())
        out.append(expr)
        todo.extend(mel.get_inputs_for_material_expression(mat, expr))
    return out


def sources(mat, alloy_inputs):
    """alloy_material.sources, as Codex's meadow() wires it: the five ground scans by texture and tile (alloy_inputs.inputs), the
    maps (Field, Mask) and the Gun lane mask (Lane)."""
    samples, params = [], {}
    for expr in reachable(mat):
        if isinstance(expr, unreal.MaterialExpressionTextureSampleParameter2D):
            params[str(expr.get_editor_property("parameter_name"))] = expr
        elif isinstance(expr, unreal.MaterialExpressionTextureSample):
            children = mel.get_inputs_for_material_expression(mat, expr)
            tex = expr.get_editor_property("texture")
            if children and tex and isinstance(children[0], unreal.MaterialExpressionMultiply):
                samples.append((tex.get_name(), children[0].get_editor_property("const_b"), expr))
    pins = {key: (node, "RGB") for key, node in alloy_inputs.inputs(samples).items()}
    for key, name in (("Field", "ValeAlbedo"), ("Mask", "ValeSubstrate"), ("Lane", "LaneMask")):
        if name not in params:
            raise ValueError(f"{mat.get_name()} has no {name} parameter")
        pins[key] = (params[name], "RGB")
    return pins


def custom(mat, code, kind, x, y, **inputs):
    node = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", kind)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    for name, (src, port) in inputs.items():
        if not mel.connect_material_expressions(src, port, node, name):
            raise RuntimeError(f"cannot connect {name}")
    return node


def strip_paint(mat, default_tex):
    """Codex's Strip from the game's strip texture (his study's vertex RGB): AlloyStrip at AlloyArea, 0 outside it."""
    position = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1200, 5200)
    area = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -1200, 5400)
    area.set_editor_property("parameter_name", "AlloyArea")
    area.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))  # 0: no strip until the game sets it
    uv = custom(mat, rules.strip_uv_hlsl(), unreal.CustomMaterialOutputType.CMOT_FLOAT2, -900, 5300,
                LocationCm=(position, ""), Area=(area, ""), AreaW=(area, "A"))
    sample = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 5300)
    sample.set_editor_property("parameter_name", "AlloyStrip")
    sample.set_editor_property("texture", default_tex)
    sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    sample.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    if not mel.connect_material_expressions(uv, "", sample, "UVs"):
        raise RuntimeError("AlloyStrip uv")
    return custom(mat, rules.strip_mask_hlsl(), unreal.CustomMaterialOutputType.CMOT_FLOAT3, -300, 5300,
                  UV=(uv, ""), Strip=(sample, "RGB"))


def set_defaults(mat, values):
    """Codex's study values as the trial material's parameter defaults (the game sets only the strip's)."""
    left = dict(values)
    for expr in reachable(mat):
        if isinstance(expr, (unreal.MaterialExpressionScalarParameter, unreal.MaterialExpressionVectorParameter)):
            name = str(expr.get_editor_property("parameter_name"))
            if name in left:
                value = left.pop(name)
                expr.set_editor_property("default_value", unreal.LinearColor(*value) if isinstance(value, tuple) else float(value))
    if left:
        raise ValueError(f"{mat.get_name()} has no parameters {sorted(left)}")


def trial_ground(ruts, till):
    folder = ground.FOLDER
    albedo = asset(f"{folder}/T_ValeGround_Albedo", unreal.Texture2D)
    substrate = asset(f"{folder}/T_ValeGround_Substrate", unreal.Texture2D)
    sets = {}
    for key, (aid, tile_a, tile_b) in ground.SETS.items():
        sets[key] = (aid, tile_a, tile_b, asset(f"{folder}/T_{aid}_Color", unreal.Texture2D),
                     asset(f"{folder}/T_{aid}_NormalDX", unreal.Texture2D))
    warp = asset(f"{folder}/T_{ground.WARP_SET}_Height", unreal.Texture2D)
    neutral = asset(f"{folder}/T_ValeTraffic_Default", unreal.Texture2D)
    surface, alloy_inputs = court_module("alloy_surface"), court_module("alloy_inputs")
    lane_area = rules.study_area(rules.COURT / "alloy_study.py", "LaneArea")
    root_area = rules.study_area(rules.COURT / "alloy_study.py", "RootArea")

    def passes(mat):
        tread = ground.tread_pass()
        # alloy_study.Study.field: the Gun lane first, on the finished ground.
        tread.connect(mat, ruts, prefix="Lane", surface=rules.shader(rules.COURT / "gun_light.py", "RUTS"),
                      height=rules.shader(rules.COURT / "gun_light.py", "HEIGHT"))
        # alloy_material.meadow: the Alloy surface on the Till detail, Strip from the profile, no parked belt (Press 0).
        pins = sources(mat, alloy_inputs)
        pins["Strip"] = (strip_paint(mat, neutral), "")
        zero = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 5600)
        zero.set_editor_property("r", 0.0)
        pins["Press"] = (zero, "")
        tread.connect(mat, till, prefix="Root", surface=surface.surface("", surface.PARKED),
                      height=rules.shader(rules.COURT / "reed_study.py", "RELIEF"), surface_inputs=pins)

    mat = ground.build_material(albedo, substrate, sets, warp, neutral, name=TRIAL, extra=passes)
    set_defaults(mat, {"LaneArea": lane_area, "LaneAmount": 1.0, "RootArea": root_area, "RootAmount": 1.0})
    mel.recompile_material(mat)
    mat.modify(True)
    if not eal.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError(f"cannot save {TRIAL}")
    print("CONTENTION vale alloy: ground", mat.get_path_name(), "LaneArea", lane_area, "RootArea", root_area)


def paint():
    if eal.does_asset_exist(PAINT_TO) and not eal.delete_asset(PAINT_TO):  # only the game's run-time instances use it
        raise RuntimeError(f"cannot replace {PAINT_TO}")
    mat = eal.duplicate_asset(PAINT_FROM, PAINT_TO)
    if not isinstance(mat, unreal.Material):
        raise ValueError(f"cannot copy {PAINT_FROM}")
    base = mel.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
    normal = mel.get_material_property_input_node(mat, prop.MP_NORMAL)
    orm = mel.get_material_property_input_node(mat, prop.MP_ROUGHNESS)
    if (not isinstance(base, unreal.MaterialExpressionMultiply) or not isinstance(normal, unreal.MaterialExpressionTextureSample)
            or normal.get_editor_property("texture").get_name() != "T_adc_normal"
            or orm.get_editor_property("texture").get_name() != "T_adc_orm"
            or mel.get_material_property_input_node_output_name(mat, prop.MP_ROUGHNESS) != "G"):
        raise ValueError("M_Vehicle_adc is not the setup_vehicles_r13.py graph (tinted atlas, T_adc_normal, T_adc_orm G)")
    court_py = rules.COURT
    wear = rules.shader(court_py / "gun_material.py", "WEAR")
    coat = rules.shader(court_py / "alloy_material.py", "COAT")
    normal_code = rules.shader(court_py / "alloy_material.py", "NORMAL")
    rough_code = rules.shader(court_py / "alloy_material.py", "ROUGH")
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -2400, 4700)
    uv.set_editor_property("coordinate_index", 0)
    position = mel.create_material_expression(mat, unreal.MaterialExpressionPreSkinnedPosition, -2400, 4100)
    rest = mel.create_material_expression(mat, unreal.MaterialExpressionVertexInterpolator, -2200, 4100)
    if not mel.connect_material_expressions(position, "", rest, ""):
        raise RuntimeError("rest position")
    soil = mel.create_material_expression(mat, unreal.MaterialExpressionTextureObject, -2400, 3500)
    soil.set_editor_property("texture", asset(f"{ground.FOLDER}/T_Ground112_Color", unreal.Texture2D))
    turret = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -2400, 3900)
    turret.set_editor_property("parameter_name", "OnTurret")
    turret.set_editor_property("default_value", 0.0)
    failed = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -2400, 4300)
    failed.set_editor_property("r", 0.0)  # the live game has no gun-loss sleeve (gun_material.BARREL): only the coat
    finish = custom(mat, wear + coat + "return enamel;\n", unreal.CustomMaterialOutputType.CMOT_FLOAT3, -2000, 3300,
                    Base=(base, ""), LP=(rest, ""), Soil=(soil, ""), Turret=(turret, ""), Failed=(failed, ""))
    smooth = custom(mat, normal_code, unreal.CustomMaterialOutputType.CMOT_FLOAT3, -2000, 4700, Norm=(normal, ""), UV=(uv, ""))
    rough = custom(mat, rough_code, unreal.CustomMaterialOutputType.CMOT_FLOAT1, -2000, 4900, Dry=(orm, "G"), UV=(uv, ""))
    for node, slot in ((finish, prop.MP_BASE_COLOR), (smooth, prop.MP_NORMAL), (rough, prop.MP_ROUGHNESS)):
        if not mel.connect_material_property(node, "", slot):
            raise RuntimeError(f"cannot connect {slot}")
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError(f"cannot save {PAINT_TO}")
    print("CONTENTION vale alloy: paint", mat.get_path_name())


def run():
    kits = court()
    write_profile(kits)
    trial_ground(gun_ruts(kits), till_detail(kits))
    paint()
    print("CONTENTION vale alloy ready from", kits)


if __name__ in ("__main__", "__builtin__"):
    run()
