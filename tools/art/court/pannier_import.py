"""Build the pair in a physical Reload stage. Never modify the Ardent assets."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue
from ardent_import import finish
from brew import private_stage
from pannier_skin import CAGE, LOAD, CUT, PINS, SAG, FITTINGS
from vale_hauler_import import import_part, rules

DEST = "/Game/Bench/Court/Pannier"


def install(root, kit):
    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(root, stage)
    if (stage / "Content/Bench/Court/Pannier").exists():
        raise FileExistsError("Use a fresh Pannier destination")
    release = json.loads(Path(__file__).with_name("pannier_release.json").read_bytes())
    if (release != json.loads((kit / "pannier.json").read_bytes())
            or sha256((kit / "load.raw").read_bytes()).hexdigest() != release["surface"]):
        raise ValueError("Unexpected payload")
    tasks = []
    for kind, row in zip(("Cage", "Load", "Carrier"), release["meshes"], strict=True):
        name = "SM_Pannier_" + kind
        path = kit / (name + ".fbx")
        if (row["name"] != name or row != json.loads(path.with_suffix(".json").read_bytes())
                or sha256(path.read_bytes()).hexdigest() != row["sha256"]):
            raise ValueError(name)
        tasks.append((kind, path, rules.check_record(row)))
    for kind, path, row in tasks:
        cloth = kind == "Load"
        code = {"Cage": CAGE, "Load": LOAD, "Carrier": FITTINGS}[kind]
        mat = finish("M_Pannier_" + kind, 0.0 if kind == "Carrier" else 1.87,
                     dest=DEST, code=code, cutout=(CUT, PINS) if cloth else None,
                     displacement=(SAG, PINS) if cloth else None)
        report = import_part(path, row, mat, DEST)
        if report["triangles"] != row["triangles"] or report["materials"] != [mat.get_path_name()]:
            raise ValueError(path)
