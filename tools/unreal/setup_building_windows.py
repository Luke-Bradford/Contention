"""Write the Window_ sockets (#708) on map 01's run-20 building meshes that setup_buildings_r20.py imported, without importing anything.

Garrisoned men are drawn at these sockets (ContentionGarrisonWindows): one per pane of the model's glass, read from the run's LOD0 GLB
(building_r20.glazing_panes). setup_buildings_r20.py writes them on every import too; this script adds them to meshes imported before
#708, and is safe to run again (old Window_ sockets are replaced).

Run headless from the repo root, under the shared editor lock (it only edits and saves 11 meshes):
  set CONTENTION_BUILDINGS_R20=D:/Contention/work/assets-r20-map01-buildings   (the folder with manifest.json; this is the default)
  UnrealEditor-Cmd.exe <worktree>\\Contention.uproject -run=pythonscript -unattended -script="<worktree>/tools/unreal/setup_building_windows.py"
A building whose mesh is not imported is skipped; a mesh whose bounds do not match its file stops the run.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_r20  # noqa: E402  (this folder: pure rules and tests)
import building_sockets  # noqa: E402  (this folder)

SOURCE = os.environ.get("CONTENTION_BUILDINGS_R20", "D:/Contention/work/assets-r20-map01-buildings")
MESHES = "/Game/Environment/Buildings/Meshes"
eal = unreal.EditorAssetLibrary


def log(msg):
    unreal.log(f"[setup_building_windows] {msg}")


def main():
    with open(os.path.join(SOURCE, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    problems = building_r20.check_manifest(manifest)
    if problems:
        raise SystemExit("run-20 manifest rejected: " + "; ".join(problems))
    done = 0
    for b in manifest["buildings"]:
        path = f"{MESHES}/SM_{b['id']}"
        if not eal.does_asset_exist(path):
            log(f"{b['id']}: no mesh at {path}, skipped")
            continue
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            raise SystemExit(f"{b['id']}: {path} is not a static mesh")
        with open(os.path.join(SOURCE, b["lods"]["lod0"]["glb"]), "rb") as f:
            count = building_sockets.set_window_sockets(mesh, f.read())
        mesh.modify(True)
        if not eal.save_loaded_asset(mesh, False):
            raise SystemExit(f"{b['id']}: {path} was not saved")
        building_sockets.check_window_sockets(unreal.load_asset(path), count)
        done += 1
        log(f"{b['id']}: {count} window sockets")
    log(f"done: {done} meshes")


if __name__ == "__main__":
    main()
