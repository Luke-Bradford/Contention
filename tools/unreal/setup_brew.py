"""Build Codex's ammunition fire gas (Brew907, #1173, tools/art/court/BREW.md) for brewed-up Wreck13 wrecks, in the lane's own folder.

Run headless from the repo root under the editor lock, after setup_hull_fire.py (the material reads V_HullFire and the roof column's
V_RoofSmoke), with rendering (the builder reads the volume's built size and, on the check, the material's compiled texture list; both
are empty under -nullrhi):
  set CONTENTION_BREW=<folder>   (Codex's private Brew907 pack; default: Saved/Court/Brew907 in the main checkout, found through git's
                                  common dir so a lane worktree reads the same pack)
  set CONTENTION_BREW_CHECK=1    (change nothing, only Codex's verify pass: the run after an editor restart, BREW.md; also checks
                                  that M_Brew carries Coal's shader, below)
  set CONTENTION_BREW_MATERIAL=1 (#1186: only M_Brew again, over the existing T_ and V_Brew and Hull907's volumes: how a built
                                  project takes a shader change)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_brew.py"

Writes (Content/ lives in Perforce, never git); a build run deletes and rebuilds exactly these, in a fresh folder:
  /Game/Fx/Brew/T_Brew   the 4096 x 3072 slice sheet (48 frames of the 64^3 field, linear, masks, no mips)
  /Game/Fx/Brew/V_Brew   its 256 x 256 x 192 volume, bilinear, never streamed
  /Game/Fx/Brew/M_Brew   the brew-up gas (ContentionBrew::MaterialPath): translucent, unlit, two-sided, no depth test, Codex's Coal
                         shader (#1186, COAL.md: coal_shader.SHADERS, the exposure corrected once, the same as M_HullFire), for instanced
                         100 cm cubes with Hull907's eleven per-instance floats and Brew's three (BurstFrame, BurstAngle, BurstScale);
                         it also reads /Game/Fx/HullFire/V_HullFire and /Game/Fx/RoofSmoke/V_RoofSmoke, which are never touched here
Nothing else references them, so deleting them nulls nothing (the editor's delete is a force delete).

The graph is Codex's own builder (tools/art/court/brew_import.py, loaded as a private module, its ROOT pointed at /Game/Fx/Brew and
the Hull907 paths it reads through hull_import pointed at the lane's /Game/Fx folders; neither of Codex's modules is edited or has an
attribute assigned; the private instance's SHADERS swapped for coal_shader.SHADERS by tools/unreal/coal_material.py), so the
material is the one Codex verified. Nothing under /Game/Bench is touched: the pack's Install/Content/Bench
copies are not installed. brew_import.run checks T_Brew.png against tools/art/court/brew_release.json (this script checks it first too,
before deleting anything); it refuses a destination folder that exists, so the old folder is deleted first. Per BREW.md the check is
a separate run after a restart (CONTENTION_BREW_CHECK=1).
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git, or when git's
    common dir is not a .git folder (a bare repo or a custom git dir)."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


OUT = "/Game/Fx/Brew"                              # ContentionBrew::MaterialPath
HULL = "/Game/Fx/HullFire"                         # setup_hull_fire.py's folder (V_HullFire)
COLUMN = "/Game/Fx/RoofSmoke/V_RoofSmoke"          # setup_roof_column.py's shared volume
CODEX_ROOT = "/Game/Bench/Court/Brew"
CODEX_HULL = "/Game/Bench/Court/HullFire"
CODEX_COLUMN = "/Game/Bench/Court/RoofSmoke/V_RoofSmoke"
NAMES = ["M_Brew", "V_Brew", "T_Brew"]             # delete order: the material, then what it reads
SHEET = "T_Brew.png"                               # what brew_import.run reads from the pack
RELEASE = os.path.join(COURT, "brew_release.json")

eal = unreal.EditorAssetLibrary


def source():
    """Codex's Brew907 pack: CONTENTION_BREW, else Saved/Court/Brew907 in the main checkout. Read when run, not at import (no git
    call or environment read when another script imports this one)."""
    return Path(os.environ.get("CONTENTION_BREW") or main_checkout() / "Saved" / "Court" / "Brew907")


def log(text):
    unreal.log(f"CONTENTION brew: {text}")


def builder():
    """Codex's brew_import as a private instance (not in sys.modules), its ROOT pointed at this project's folder and the hull_import
    it reads (only ROOT and COLUMN, for the two volumes M_Brew samples) swapped on this instance for a namespace holding the lane's
    paths: Codex's hull_import module itself is never changed. Its other helpers (brew, brew_shader, muzzle_import) are imported by
    name from the court folder and only read."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location("contention_brew_import", os.path.join(COURT, "brew_import.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: nothing runs on import
    hull = getattr(module, "hull_import", None)
    if (getattr(module, "ROOT", None) != CODEX_ROOT or getattr(hull, "ROOT", None) != CODEX_HULL
            or getattr(hull, "COLUMN", None) != CODEX_COLUMN):
        raise RuntimeError(f"brew_import.py has no ROOT = '{CODEX_ROOT}' over hull_import's '{CODEX_HULL}' / '{CODEX_COLUMN}': "
                           "it changed")
    names = [f"{k}_{module.NAME}" for k in "MVT"]
    if names != NAMES:
        raise RuntimeError(f"brew_import.py builds {names}: update NAMES")
    module.ROOT = OUT
    module.hull_import = types.SimpleNamespace(ROOT=HULL, COLUMN=COLUMN)
    coal().use(module, module.NAME)
    return module


def coal():
    """tools/unreal/coal_material.py, beside this script (the commandlet does not put the script's folder on the path)."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import coal_material
    return coal_material


def clear():
    """The folder gone (brew_import.run refuses one that exists): its three assets, then the folder itself."""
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


def check(folder):
    """The pack's sheet against the release pin, before anything is deleted (brew_import.run checks it again)."""
    with open(RELEASE, encoding="utf-8") as f:
        pin = json.load(f)["sha256"][SHEET]
    path = folder / SHEET
    if not path.is_file():
        # The pack is Codex's private delivery (not in git): set CONTENTION_BREW to where it is on this machine.
        raise SystemExit(f"{path} not found: set CONTENTION_BREW to the folder holding Codex's Brew907 pack")
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != pin:
        raise SystemExit(f"{path}: sha256 {got} is not brew_release.json's {pin}")


def main():
    folder = source()
    check(folder)
    for path, script in ((f"{HULL}/V_HullFire", "setup_hull_fire.py"), (COLUMN, "setup_roof_column.py")):
        if not eal.does_asset_exist(path):
            raise SystemExit(f"{path} missing: run tools/unreal/{script} first")
    check_only = os.environ.get("CONTENTION_BREW_CHECK") == "1"
    material_only = os.environ.get("CONTENTION_BREW_MATERIAL") == "1"
    if check_only and material_only:
        raise SystemExit("CONTENTION_BREW_CHECK and CONTENTION_BREW_MATERIAL: one at a time (the check is the run after a restart)")
    brew = builder()
    if check_only:
        brew.run(folder, verify=True)  # Codex's verify pass: the volume, the material's settings, slots and textures
        digest = coal().check(eal.load_asset(f"{OUT}/M_Brew"), brew.NAME)
        log(f"{OUT}: {', '.join(NAMES)} checked; M_Brew carries coal_shader.SHADERS['{brew.NAME}'] sha256 {digest}")
    elif material_only:
        coal().remake(brew, brew.NAME, OUT, f"{HULL}/V_HullFire", COLUMN, ignition=f"{OUT}/V_Brew")
        log(f"{OUT}/M_Brew rebuilt with Coal over the existing T_ and V_Brew; run again with CONTENTION_BREW_CHECK=1 after a restart")
    else:
        clear()
        brew.run(folder)  # pin checked, made and checked (settings); the slots and textures are checked by the restart run
        for name in NAMES:
            if not eal.does_asset_exist(f"{OUT}/{name}"):
                raise RuntimeError(f"{OUT}/{name} was not built")
        log(f"{OUT}: {', '.join(NAMES)} built from {folder}; run again with CONTENTION_BREW_CHECK=1 after a restart")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION brew: FAILED: {e}")
        raise
