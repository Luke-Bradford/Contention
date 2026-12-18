"""Build Codex's roof smoke column (#1106, follow-up to #1035; tools/art/court/ROOF_SMOKE.md and PLUME.md) for burning buildings.

Run headless from the repo root under the editor lock, with rendering (the builder reads the volume's built size and, on the
check, the materials' compiled texture lists; both are empty under -nullrhi):
  set CONTENTION_COLUMN=<folder>   (Codex's private Roof1035 pack; default: Saved/Court/Roof1035 in the main checkout, found
                                  through git's common dir so a lane worktree reads the same pack)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_roof_column.py"

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Fx/RoofSmoke/T_RoofSlices  the 2D slice sheet (3072 x 3072 RGBA: 16 x 16 tiles of 192 x 192, linear, masks, no mips): the
                                   volume's source
  /Game/Fx/RoofSmoke/V_RoofSmoke   the 192 x 192 x 256 volume (4 x 4 x 4 fields of 48 x 48 x 64), bilinear, never streamed
  /Game/Fx/RoofSmoke/M_RoofSmoke   Codex's first column material (PLUME.md's comparison: Contention.RoofColumn 2)
  /Game/Fx/RoofSmoke/M_RoofPlume   the steadier column material (#1095): what burning buildings draw (ContentionRoofColumn::
                                   PlumeMaterialPath, Contention.RoofColumn 1)
Both materials are translucent, unlit, two-sided, no depth test (they clip against the scene depth themselves), for instanced
100 cm cubes with ROOF_SMOKE.md's eleven per-instance floats.

The graphs are Codex's own builders (tools/art/court/column_import.py and plume.py, loaded as private modules and pointed at this
folder, never edited): column_import.run() makes the sheet, the volume and M_RoofSmoke and checks them; M_RoofPlume is
column_import.make() with plume.py's march, exactly as plume_import.run() composes it (plume_import itself imports
column_import by name with the /Game/Bench folder, so it is not called). Nothing under /Game/Bench is touched: the pack's
Install/Content/Bench copies are not installed. column.json and T_RoofSlices.png are checked against
tools/art/court/column_release.json before anything is deleted (column_import.run checks them again).
"""
import hashlib
import importlib.util
import json
import os
import subprocess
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


SOURCE = Path(os.environ.get("CONTENTION_COLUMN") or main_checkout() / "Saved" / "Court" / "Roof1035")
RELEASE = os.path.join(COURT, "column_release.json")
OUT = "/Game/Fx/RoofSmoke"  # ContentionRoofColumn::PlumeMaterialPath / SmokeMaterialPath
CODEX_BASE = "/Game/Bench/Court/RoofSmoke"
PLUME = "M_RoofPlume"
# Delete order: the materials before the volume they read, the volume before its source sheet (the editor will not delete an
# asset still referenced).
NAMES = [PLUME, "M_RoofSmoke", "V_RoofSmoke", "T_RoofSlices"]
SOURCES = ["column.json", "T_RoofSlices.png"]  # what the build reads from the pack

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION roof column: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """The sources the build reads, before anything is deleted: each against the release pin."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)["sha256"]
    for name in SOURCES:
        path = SOURCE / name
        if not path.is_file():
            # The pack is Codex's private delivery (not in git): set CONTENTION_COLUMN to where it is on this machine.
            raise SystemExit(f"{path} not found: set CONTENTION_COLUMN to the folder holding Codex's Roof1035 pack")
        got = sha256(path)
        if got != pins[name]:
            raise SystemExit(f"{path}: sha256 {got} is not column_release.json's {pins[name]}")


def private(name):
    """Codex's module `name` from the court folder as a private instance (not in sys.modules): changing its globals changes
    nothing anyone else imports."""
    spec = importlib.util.spec_from_file_location(f"contention_{name}", os.path.join(COURT, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: nothing runs on import
    return module


def builders():
    column = private("column_import")
    # The folder is the module global BASE, read by new_volume(), make() and run().
    if getattr(column, "BASE", None) != CODEX_BASE:
        raise RuntimeError(f"column_import.py has no BASE = '{CODEX_BASE}': it changed")
    column.BASE = OUT
    plume = private("plume")
    if not (isinstance(getattr(plume, "MARCH", None), str) and isinstance(getattr(plume, "STOP", None), str)):
        raise RuntimeError("plume.py has no MARCH / STOP programs: it changed")
    return column, plume


def confirm(column):
    """plume_import.run(verify=True)'s checks of M_RoofPlume (column_import.run(verify=True) has checked the rest)."""
    material = eal.load_asset(f"{OUT}/{PLUME}")
    field = eal.load_asset(f"{OUT}/{column.FIELD}")
    if (not isinstance(material, unreal.Material) or not material.get_editor_property("used_with_instanced_static_meshes")
            or not material.get_editor_property("disable_depth_test") or not material.get_editor_property("two_sided")):
        raise RuntimeError(f"{PLUME}: unexpected material settings")
    if set(map(str, column.MEL.get_scalar_parameter_names(material))) != set(column.INPUTS):
        raise RuntimeError(f"{PLUME}: its controls are not column_import.INPUTS")
    if field not in column.MEL.get_material_used_textures(material):
        raise RuntimeError(f"{PLUME} does not read {column.FIELD} (run with -AllowCommandletRendering, not -nullrhi)")


def main():
    check()
    log(f"{SOURCE}: {', '.join(SOURCES)} match column_release.json")
    column, plume = builders()
    for name in NAMES:
        path = f"{OUT}/{name}"
        if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    column.run(SOURCE, False)  # the sheet, the volume and M_RoofSmoke, made and checked
    field = eal.load_asset(f"{OUT}/{column.FIELD}")
    # plume_import.run's composition: the same ray setup and shading, plume.py's fixed-lattice march.
    column.make(field, PLUME, column.RAY + plume.MARCH + column.SHADE + plume.STOP + column.RESULT)
    column.run(SOURCE, True)  # Codex's verify pass: controls, settings and the volume read by M_RoofSmoke
    confirm(column)
    log(f"{len(NAMES)} assets under {OUT} built and checked")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION roof column: FAILED: {e}")
        raise
