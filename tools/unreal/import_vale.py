"""Import Brodek Vale's street surface and church into the shared Content (#915).

Run headless from the worktree root, under the editor lock (Saved/Court/Editor.lock):
  set CONTENTION_VALE=D:/Repos/Contention/Saved/Court/Field/BrodekVale      (Codex's generator output; needs Street/)
  set CONTENTION_CC0=D:/Contention/tools/cc0/ambientcg
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/import_vale.py"

It reuses Codex's plan checks and material builder (tools/art/court/vale_import.py, vale_materials.py) but writes outside
/Game/Bench, which is Codex's:
  /Game/Environment/Vale/SM_ValeStreet, M_Vale_*, T_*   the street (mounted by AContentionMapView::BuildValeStreet)
  /Game/Environment/Buildings/Meshes/SM_church          the Vale church, with its Footprint_Min / Footprint_Max sockets
Other Vale plots use map 01's models through ContentionBuildingModel::ModelId, so nothing is duplicated.
"""
import os
import sys
from pathlib import Path

REPO = Path(os.environ.get("CONTENTION_REPO", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(REPO / "tools/art/court"), str(REPO / "tools/unreal")]

VALE_FOLDER = "/Game/Environment/Vale"
CHURCH_FOLDER = "/Game/Environment/Buildings/Meshes"


def run():
    import unreal
    import asset_import as api
    import vale_materials
    import vale_import

    vale_materials.FOLDER = VALE_FOLDER      # sample() and finish() read the module global at call time
    plan, layout, records = vale_import.inputs(api)
    lib = vale_materials.LIB
    for name, (path, row) in records.items():
        folder = CHURCH_FOLDER if name == "SM_church" else VALE_FOLDER
        # A re-import over an existing mesh keeps its old material slots (#933: the earlier street had an "Aggregate" slot the
        # new export lacks, so the record check failed). The two names are fixed above, never taken from a file.
        old = f"{folder}/{name}"
        if name in ("SM_ValeStreet", "SM_church") and unreal.EditorAssetLibrary.does_asset_exist(old):
            if not unreal.EditorAssetLibrary.delete_asset(old):
                raise ValueError(f"could not delete the old {old}")
        mesh = api.import_mesh(str(path), folder, row, nanite=False, vertex_colours=True)
        for i, slot in enumerate(mesh.static_materials):
            mesh.set_material(i, vale_materials.finish(str(slot.material_slot_name)))
        if not lib.save_loaded_asset(mesh, False):
            raise ValueError(name)
        print("CONTENTION vale import:", api.describe(mesh))


if __name__ in ("__main__", "__builtin__"):  # unreal -script executes the file as __main__; an import does nothing
    run()
