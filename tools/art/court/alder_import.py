"""Build private alternatives to the four vertex-painted plant materials."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from brew import private_stage
from vale_hauler_import import BRUSH, import_part, rules

DEST = "/Game/Bench/Court/Alder"
BOUGH = "/Game/Environment/Vale/Bough"
SOURCES = {
    "Bough": (BOUGH + "/M_ValeBough", .82),
    "Grass": (BOUGH + "/M_ValeBoughFade", .92),
    "Reed": (BRUSH + "/M_Reed", .87),
    "Thorn": (BRUSH + "/M_ValeThorn", .63),
}


def inputs(folder, *, release="alder_release.json"):
    pins = json.loads(Path(__file__).with_name(release).read_bytes())
    manifest = (folder / "alder.json").read_bytes()
    if sha256(manifest).hexdigest() != pins["manifest"]:
        raise ValueError("Wrong foliage release")
    rows = json.loads(manifest)
    if len(rows) != len(pins["meshes"]) or {r["name"] for r in rows} != pins["meshes"].keys():
        raise ValueError("Foliage mesh inventory")
    jobs = []
    for record in rows:
        name = record["name"]
        path = folder / (name + ".fbx")
        if (record != json.loads(path.with_suffix(".json").read_bytes())
                or [record["triangles"], record["leaf_triangles"]] != pins["meshes"][name]
                or sha256(path.read_bytes()).hexdigest() != record["sha256"]):
            raise ValueError(path)
        (slot,) = record["slots"]
        key = "Grass" if name.startswith("SM_grass") else slot
        if key not in SOURCES:
            raise ValueError("Unexpected foliage material " + key)
        jobs.append((path, rules.check_record(record), key))
    return jobs


def light(mat, amount):
    """Preserve the existing sidedness, roughness and grass fade graph."""
    lib = ue.MaterialEditingLibrary
    tint = lib.get_material_property_input_node(mat, ue.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(tint, ue.MaterialExpressionVertexColor):
        raise ValueError("Expected plant vertex paint")
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    scale = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -520, 480)
    scale.set_editor_property("const_b", amount)
    transmit = lib.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 480)
    for src, output, dest, pin in ((tint, "A", scale, "A"), (scale, "", transmit, "B"),
                                   (tint, "", transmit, "A")):
        if not lib.connect_material_expressions(src, output, dest, pin):
            raise RuntimeError("Leaf mask connection")
    if not lib.connect_material_property(transmit, "", ue.MaterialProperty.MP_SUBSURFACE_COLOR):
        raise RuntimeError("Foliage transmission")
    lib.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(mat.get_name())


def install(root, folder):
    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(root, stage)
    assets = ue.EditorAssetLibrary
    package = stage / "Content" / DEST.removeprefix("/Game/")
    if package.exists() or assets.does_directory_exist(DEST):
        raise FileExistsError(DEST)
    jobs = inputs(folder)
    names = {key: DEST + "/M_Alder_" + key for key in SOURCES}
    paths = [*names.values(), *(DEST + "/" + rec["name"] for _, rec, _ in jobs)]
    if len(paths) != len(set(paths)) or any(assets.does_asset_exist(p) for p in paths):
        raise FileExistsError("Alder material or mesh already present")
    if not all(assets.does_asset_exist(src) for src, _ in SOURCES.values()):
        raise FileNotFoundError("Load Bough, Wattle and Reed first")
    pending = []
    try:
        mats = {}
        for key, (src, amount) in SOURCES.items():
            pending.append(names[key])
            mat = assets.duplicate_asset(src, names[key])
            if not mat:
                raise RuntimeError(src)
            light(mat, amount)
            mats[key] = mat
        for path, rec, key in jobs:
            pending.append(DEST + "/" + rec["name"])
            report = import_part(path, rec, mats[key], DEST)
            if report["triangles"] != rec["triangles"] or report["materials"] != [mats[key].get_path_name()]:
                raise ValueError(path)
    except Exception:
        for target in reversed(pending):
            try:
                if assets.does_asset_exist(target) and not assets.delete_asset(target):
                    ue.log_warning("Discard this disposable project after failure at " + target)
            except Exception as error:
                ue.log_warning(f"Could not unwind {target}: {error}")
        raise
