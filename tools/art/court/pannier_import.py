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
# The carrier uses the hull pivot. The turret socket is 187 cm above it.
LIFT = {"Carrier": 0.0, "Cage": 1.87, "Load": 1.87}


def install(root, kit):
    stage = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(root, stage)
    assets = ue.EditorAssetLibrary
    if (stage / "Content/Bench/Court/Pannier").exists() or assets.does_directory_exist(DEST):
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
    create(tasks, assets)


def create(tasks, assets):
    # An editor-only asset can exist even before the package directory is on disk.
    for kind, _, _ in tasks:
        for prefix in ("M_", "SM_"):
            target = DEST + "/" + prefix + "Pannier_" + kind
            if assets.does_asset_exist(target):
                raise FileExistsError(target)
    pending = []
    try:
        for kind, path, row in tasks:
            cloth = kind == "Load"
            code = {"Cage": CAGE, "Load": LOAD, "Carrier": FITTINGS}[kind]
            pending.append(DEST + "/M_Pannier_" + kind)
            mat = finish("M_Pannier_" + kind, LIFT[kind],
                         dest=DEST, code=code, cutout=(CUT, PINS) if cloth else None,
                         displacement=(SAG, PINS) if cloth else None)
            pending.append(DEST + "/SM_Pannier_" + kind)
            report = import_part(path, row, mat, DEST)
            if report["triangles"] != row["triangles"] or report["materials"] != [mat.get_path_name()]:
                raise ValueError(path)
    except Exception:
        for target in reversed(pending):
            try:
                if assets.does_asset_exist(target) and not assets.delete_asset(target):
                    ue.log_warning("Discard this private stage after failed cleanup of " + target)
            except Exception as error:
                ue.log_warning(f"Could not unwind {target}: {error}")
        raise
