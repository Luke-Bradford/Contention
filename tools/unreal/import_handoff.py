"""Imports hand-off meshes through the shared importer and reports what arrived (#758).

Run with the editor closed and the editor lock held:
  UnrealEditor-Cmd.exe <project> -run=pythonscript -script="<this file>" -unattended
Environment:
  CONTENTION_HANDOFF        ';'-separated FBX paths; each has its record beside it (<same name>.json)
  CONTENTION_HANDOFF_DEST   content folder to import into, e.g. /Game/Bench/Swap
  CONTENTION_HANDOFF_MATS   optional content folder holding materials named M_Court_<slot> (or <prefix><slot> with
                            CONTENTION_HANDOFF_PREFIX); a slot with no such material keeps the engine default and is listed
  CONTENTION_HANDOFF_NAMES  optional ';'-separated asset names, one per FBX in order (default: the record's name): the game's building
                            models are SM_<building id> and SM_<building id>_s<state> (#760), not the art side's revision names
  CONTENTION_HANDOFF_OUT    JSON report path
Every record and file is checked before the first import. A mesh that then does not match its record raises HandoffError: it is
checked in a scratch folder and never replaces the real asset; nothing after it is imported; the meshes before it stay imported.
"""
import json
import os
import re
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_import  # noqa: E402

eal = unreal.EditorAssetLibrary


def main():
    files = [f for f in os.environ["CONTENTION_HANDOFF"].split(";") if f]
    dest = os.environ["CONTENTION_HANDOFF_DEST"]
    if not re.fullmatch(r"/Game(/[A-Za-z0-9_]+)+", dest):
        raise RuntimeError(f"destination {dest!r} is not a content folder path")
    mats, prefix = os.environ.get("CONTENTION_HANDOFF_MATS"), os.environ.get("CONTENTION_HANDOFF_PREFIX", "M_Court_")
    records = []
    for fbx in files:                      # all inputs first: a bad record or a missing file stops the run before anything is touched
        if not os.path.isfile(fbx):
            raise asset_import.HandoffError(f"mesh file not found: {fbx}")
        records.append(asset_import.read_record(os.path.splitext(fbx)[0] + ".json"))
    if len({r["name"] for r in records}) != len(records):
        raise asset_import.HandoffError(f"two records share a name: {[r['name'] for r in records]}")
    names = [n for n in os.environ.get("CONTENTION_HANDOFF_NAMES", "").split(";") if n] or [r["name"] for r in records]
    if len(names) != len(files) or len(set(names)) != len(names) or not all(re.fullmatch(asset_import.rules.NAME, n) for n in names):
        raise asset_import.HandoffError(f"CONTENTION_HANDOFF_NAMES must give one distinct asset name (letters, digits, _) per file: {names}")
    report = []
    for fbx, rec, name in zip(files, records, names):
        mesh = asset_import.import_mesh(fbx, dest, rec, name=name)
        unbound = []
        if mats:
            for i, slot in enumerate(rec["slots"]):
                path = f"{mats}/{prefix}{slot}"
                material = unreal.load_asset(path) if eal.does_asset_exist(path) else None
                if isinstance(material, unreal.MaterialInterface):
                    mesh.set_material(i, material)
                elif material is not None:
                    raise asset_import.HandoffError(f"{rec['name']}: {path} exists but is not a material (or failed to load); slot {slot} left as it was")
                else:
                    unbound.append(slot)
            eal.save_loaded_asset(mesh)
        report.append(dict(asset_import.describe(mesh), record=rec["name"], state=rec.get("state"), unbound_slots=unbound))
    with open(os.environ["CONTENTION_HANDOFF_OUT"], "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    unreal.log(f"CONTENTION handoff import: {[r['asset'] for r in report]}")


main()
