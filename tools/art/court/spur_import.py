"""Import rigid sheets in a private project with the Ardent carrier installed."""

import json
from pathlib import Path

import unreal as ue

import ardent_import
from brew import private_stage
from spur_sheet import NAMES
from vale_hauler_import import import_part, rules

DEST = "/Game/Bench/Court/Spur"


def run(folder):
    from hashlib import sha256

    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(stage.parent, stage)
    if (stage / "Content/Bench/Court/Spur").exists() or ue.EditorAssetLibrary.does_directory_exist(DEST):
        raise FileExistsError("Use a fresh Spur destination")
    pins = json.loads(Path(__file__).with_name("spur_release.json").read_bytes())
    for key, digest in pins.items():
        if sha256((folder / key).read_bytes()).hexdigest() != digest:
            raise ValueError(key)
    mat = ue.load_asset(ardent_import.DEST + "/M_Ardent_Plate")
    if (not mat or mat.get_editor_property("blend_mode") != ue.BlendMode.BLEND_MASKED
            or not mat.get_editor_property("used_with_instanced_static_meshes")):
        raise ValueError("Need the masked Ardent plate material")
    rows = json.loads((folder / "parts.json").read_bytes())
    for name, row in zip(NAMES, rows, strict=True):
        part = "SM_Spur_" + name
        if (row["name"] != part or row["sha256"] != pins[part + ".fbx"]
                or row != json.loads((folder / (part + ".json")).read_bytes())):
            raise ValueError(part)
        rules.check_record(row)
    try:
        for row in rows:
            stats = import_part(folder / (row["name"] + ".fbx"), row, mat, DEST)
            if stats["triangles"] != row["triangles"] or stats["materials"] != [mat.get_path_name()]:
                raise ValueError(row["name"])
            ue.log("SPUR imported " + row["name"])
    except Exception as exc:
        raise RuntimeError(f"Partial import at {DEST}. Retry in a fresh private stage.") from exc
