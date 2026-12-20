"""Optional Run 13 ADC carrier. Never save over the installed driver."""

from pathlib import Path

import unreal as ue

import brew
import patina_import
from rivet_bake import check_models
import rivet_shader

SOURCE = "/Game/Units/Vehicles/Combat/Wreck13/M_Wreck13Char"
DEST = "/Game/Bench/Court/Rivet/M_Rivet_adc"


def coat(code, base, rest, sources):
    inputs = {name: sources[name] for name in patina_import.NAMES}
    inputs.update(Original=base, Rest=rest)
    return code("Local deposits", rivet_shader.COAT, -870, -1460, inputs)


def build(root):
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    brew.private_stage(root, project)
    check_models(project / "Content")
    if ue.EditorAssetLibrary.does_asset_exist(DEST):
        raise FileExistsError(DEST)
    patina_import.build("adc", destination=DEST, coat=coat)
