"""Blender 5.3. Export the two optional close-camera shells in Wreck13 axes."""

from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brew_fittings
from combat_export import array_mesh
from court_fbx import write_fbx, save_json


def export(folder):
    folder.mkdir(exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    records = []
    for part, mesh in (("Hull", brew_fittings.hull()), ("Turret", brew_fittings.turret())):
        # Kit X is negative UE Y. Blender -Y becomes UE X after FBX conversion
        # and the kit's -90 degree yaw in the presenter.
        p = np.asarray(mesh.p)[:, [1, 0, 2]] * [-1.0, -1.0, 1.0]
        f = np.asarray(mesh.tri).reshape(-1, 3)
        ob = array_mesh("SM_Ardent_" + part, [(p, f, np.asarray(mesh.rgb))], "ArdentFittings")
        row = write_fbx(ob, folder, unit="adc_mbt", attach=part, local_yaw_deg=-90)
        if row["triangles"] != len(f):
            raise ValueError(part)
        records.append(row)
    save_json(folder / "fittings.json", records)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
