"""Build Codex's hull fire (#907 step 6, tools/art/court/HULL_FIRE.md) for burning Wreck13 wrecks, in the lane's own folder.

Run headless from the repo root under the editor lock, after setup_roof_column.py (the material reads its volume), with rendering
(the builder reads the volumes' built sizes and, on the check, the material's compiled texture list; both are empty under -nullrhi):
  set CONTENTION_HULL=<folder>   (Codex's private Hull907 pack; default: Saved/Court/Hull907 in the main checkout, found through git's
                                  common dir so a lane worktree reads the same pack)
  set CONTENTION_HULL_CHECK=1    (change nothing, only Codex's verify pass: the run after an editor restart, HULL_FIRE.md)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_hull_fire.py"

Writes (Content/ lives in Perforce, never git); a build run deletes and rebuilds exactly these, in a fresh folder:
  /Game/Fx/HullFire/T_HullFire   the 3072 x 1920 slice sheet (64 frames of the 48 x 40 x 48 field, linear, masks, no mips)
  /Game/Fx/HullFire/V_HullFire   its 192 x 160 x 192 volume (4 x 4 x 4 fields), bilinear, never streamed
  /Game/Fx/HullFire/M_HullFire   the hull fire (ContentionHullFire::MaterialPath): translucent, unlit, two-sided, no depth test,
                                 for instanced 100 cm cubes with HULL_FIRE.md's eleven per-instance floats; it also reads the roof
                                 column's /Game/Fx/RoofSmoke/V_RoofSmoke (the black column's field), which is never touched here
Nothing else references them, so deleting them nulls nothing (the editor's delete is a force delete). The light track
(hull_light.json) is not an asset: tools/unreal/hull_fire_table.py compiles it into the C++.

The graph is Codex's own builder (tools/art/court/hull_import.py, loaded as a private module, its ROOT pointed at /Game/Fx/HullFire
and its COLUMN at the roof column's volume, never edited), so the material is the one Codex verified. Nothing under /Game/Bench is
touched: the pack's Install/Content/Bench copies are not installed. hull_import.run checks T_HullFire.png and hull_light.json against
tools/art/court/hull_fire_release.json (this script checks them first too, before deleting anything) and the column volume's
settings before it builds; it refuses a destination folder that
exists, so the old folder is deleted first. Per HULL_FIRE.md the check is a separate run after a restart (CONTENTION_HULL_CHECK=1),
a full 60 s after the build's editor has gone.
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    return Path(common).parent


SOURCE = Path(os.environ.get("CONTENTION_HULL") or main_checkout() / "Saved" / "Court" / "Hull907")
CHECK_ONLY = os.environ.get("CONTENTION_HULL_CHECK") == "1"
OUT = "/Game/Fx/HullFire"                          # ContentionHullFire::MaterialPath
COLUMN = "/Game/Fx/RoofSmoke/V_RoofSmoke"          # setup_roof_column.py's shared volume
CODEX_ROOT = "/Game/Bench/Court/HullFire"
CODEX_COLUMN = "/Game/Bench/Court/RoofSmoke/V_RoofSmoke"
NAMES = ["M_HullFire", "V_HullFire", "T_HullFire"]  # delete order: the material, then what it reads
SOURCES = ["T_HullFire.png", "hull_light.json"]     # what hull_import.run reads from the pack
RELEASE = os.path.join(COURT, "hull_fire_release.json")

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION hull fire: {text}")


def builder():
    """Codex's hull_import as a private instance (not in sys.modules), ROOT and COLUMN pointed at this project's folders: changing
    its globals changes nothing anyone else imports. Its helpers (hull_fire, hull_shader, muzzle_import) are imported by name from
    the court folder and only read."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location("contention_hull_import", os.path.join(COURT, "hull_import.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: nothing runs on import
    if getattr(module, "ROOT", None) != CODEX_ROOT or getattr(module, "COLUMN", None) != CODEX_COLUMN:
        raise RuntimeError(f"hull_import.py has no ROOT = '{CODEX_ROOT}' / COLUMN = '{CODEX_COLUMN}': it changed")
    names = [f"{k}_{module.NAME}" for k in "MVT"]
    if names != NAMES:
        raise RuntimeError(f"hull_import.py builds {names}: update NAMES")
    module.ROOT = OUT
    module.COLUMN = COLUMN
    return module


def clear():
    """The folder gone (hull_import.run refuses one that exists): its three assets, then the folder itself."""
    for name in NAMES:
        path = f"{OUT}/{name}"
        if not eal.does_asset_exist(path):
            continue
        others = [str(p) for p in eal.find_package_referencers_for_asset(path, True) if str(p) not in {f"{OUT}/{n}" for n in NAMES}]
        if others:
            # The delete is a force delete: it would null these references, not refuse.
            raise RuntimeError(f"{path} is referenced by {others}: not deleted")
        if not eal.delete_asset(path) or eal.does_asset_exist(path):
            raise RuntimeError(f"{path} could not be deleted")
    if eal.does_directory_exist(OUT) and not eal.delete_directory(OUT):
        raise RuntimeError(f"{OUT} could not be deleted")


def check():
    """The pack's sources against the release pins, before anything is deleted (hull_import.run checks them again)."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)["sha256"]
    for name in SOURCES:
        path = SOURCE / name
        if not path.is_file():
            # The pack is Codex's private delivery (not in git): set CONTENTION_HULL to where it is on this machine.
            raise SystemExit(f"{path} not found: set CONTENTION_HULL to the folder holding Codex's Hull907 pack")
        with open(path, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
        if got != pins[name]:
            raise SystemExit(f"{path}: sha256 {got} is not hull_fire_release.json's {pins[name]}")


def main():
    check()
    if not eal.does_asset_exist(COLUMN):
        raise SystemExit(f"{COLUMN} missing: run tools/unreal/setup_roof_column.py first")
    hull = builder()
    if CHECK_ONLY:
        hull.run(SOURCE, verify=True)  # Codex's verify pass: the sheet, the volume, the material's settings, slots and textures
        log(f"{OUT}: {', '.join(NAMES)} checked")
    else:
        clear()
        hull.run(SOURCE)  # pins checked, made and checked (settings); the slots and textures are checked by the restart run
        for name in NAMES:
            if not eal.does_asset_exist(f"{OUT}/{name}"):
                raise RuntimeError(f"{OUT}/{name} was not built")
        log(f"{OUT}: {', '.join(NAMES)} built from {SOURCE}; run again with CONTENTION_HULL_CHECK=1 after a restart")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION hull fire: FAILED: {e}")
        raise
