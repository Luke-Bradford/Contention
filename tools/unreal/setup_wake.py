"""Build Codex's wake strip (#1104, Part of #904; tools/art/court/WAKE.md) for the rocket and missile trails in the battle view.

Run headless from the repo root under the editor lock:
  set CONTENTION_WAKE=<folder>   (Codex's private pack; default: Saved/Court/Wake1062 in the main checkout, found through
                                git's common dir so a lane worktree reads the same pack)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_wake.py"

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Fx/Wake/T_Wake   the 512 x 512 linear BC7 atlas: four 128 x 512 columns of rolling exhaust (R shade, A fresh, G loose,
                         B dispersed coverage), never streamed
  /Game/Fx/Wake/M_Wake   translucent, lit like M_VfxPuff (non-directional volumetric, 120 cm depth fade), for instanced 100 cm
                         planes with six per-instance floats (RGB, alpha, column, age over life); ContentionVfxComponent's Wake
                         batch draws the trail's line segments with it (ContentionVfx::WakeMaterialPath)
The graph is Codex's own builder (tools/art/court/wake_import.py, loaded as a private module and pointed at this folder, never
edited), so the material is the one Codex staged. Its run() wants a blank private project and the staged /Game/Bench copies, so
this calls its load_strip() and make() and then repeats run()'s checks of the built assets (texture settings, material flags,
size, the material reading the atlas, by package reference). Nothing under /Game/Bench and no existing /Game/Fx package is
touched: the pack's Install/Content/Bench copies are not installed. T_Wake.png is checked against
tools/art/court/wake_release.json before anything is deleted (Codex's check_files checks it again).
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


SOURCE = Path(os.environ.get("CONTENTION_WAKE") or main_checkout() / "Saved" / "Court" / "Wake1062")
RELEASE = os.path.join(COURT, "wake_release.json")
BUILDER = os.path.join(COURT, "wake_import.py")
OUT = "/Game/Fx/Wake"  # ContentionVfx::WakeMaterialPath
# Delete order: the material before the texture it reads (the editor will not delete an asset still referenced).
NAMES = ["M_Wake", "T_Wake"]

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION wake: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """The one source the build reads, before anything is deleted: T_Wake.png against the release pin."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)["sha256"]
    png = SOURCE / "T_Wake.png"
    if not png.is_file():
        # The pack is Codex's private delivery (not in git): set CONTENTION_WAKE to where it is on this machine.
        raise SystemExit(f"{png} not found: set CONTENTION_WAKE to the folder holding Codex's Wake1062 pack")
    got = sha256(png)
    if got != pins["T_Wake.png"]:
        raise SystemExit(f"{png}: sha256 {got} is not wake_release.json's {pins['T_Wake.png']}")


def builder():
    # wake_import imports ruin_fire_import (Codex's shared helpers) by name: the court folder goes on the path.
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location("wake_import", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: nothing runs on import
    # A private instance (not in sys.modules), so pointing it at the lane's folder changes nothing anyone else imports. The
    # folder is the module global ROOT, read by load_strip(), make() and run().
    if getattr(module, "ROOT", None) != "/Game/Bench/Court/Wake":
        raise RuntimeError(f"{BUILDER}: no ROOT = '/Game/Bench/Court/Wake'; wake_import.py changed")
    module.ROOT = OUT
    return module


def confirm(wake):
    """run()'s checks of the built pair, without its blank-project and staged-copy checks."""
    tex = eal.load_asset(f"{OUT}/T_Wake")
    mat = eal.load_asset(f"{OUT}/M_Wake")
    if not isinstance(tex, unreal.Texture2D) or not isinstance(mat, unreal.Material):
        raise RuntimeError("wrong material or texture class")
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = editor.get_editor_world() if editor else None
    unreal.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
    for obj, expected in ((tex, wake.settings()), (mat, wake.properties())):
        for key, value in expected.items():
            got = obj.get_editor_property(key)
            if got != value:
                raise RuntimeError(f"{obj.get_name()}.{key} is {got}, not {value}")
    if (tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (512, 512):
        raise RuntimeError(f"T_Wake is {tex.blueprint_get_size_x()} x {tex.blueprint_get_size_y()}, not 512 x 512")
    # Codex's run() asks get_material_used_textures, which is empty under -nullrhi (no shader map compiled): the package
    # references say the same without a renderer, once the asset registry has read the two new packages (the commandlet's
    # registry does not see a save by itself).
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([OUT], True)
    referencers = [str(p) for p in eal.find_package_referencers_for_asset(f"{OUT}/T_Wake", load_assets_to_confirm=True)]
    if f"{OUT}/M_Wake" not in referencers:
        raise RuntimeError(f"M_Wake does not read T_Wake (T_Wake's referencers: {referencers})")


def main():
    check()
    wake = builder()
    wake.check_files(SOURCE, False)  # Codex's own check: the release record's shape and the PNG's hash
    log(f"{SOURCE}/T_Wake.png matches wake_release.json")
    for name in NAMES:
        path = f"{OUT}/{name}"
        if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    wake.make(wake.load_strip(SOURCE))
    confirm(wake)
    log(f"{len(NAMES)} assets under {OUT} built and checked")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION wake: FAILED: {e}")
        raise
