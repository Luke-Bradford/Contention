"""Build Codex's burnt ruin materials (#1073, tools/art/court/RUIN_FIRE.md) in the lane's own folder for the battle view.

Run headless from the repo root, after setup_ruins.py (it needs /Game/Environment/Ruins/Textures/T_Ruin_*), under the editor lock:
  set CONTENTION_RUIN_FIRE=D:/Repos/Contention/Saved/Court/Fire1035   (Codex's private pack; this is the default)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_ruin_fire.py"
Codex's checks (pixel instruction counts, the kit's slots and bounds) need a rendering commandlet and the run-14 kit folder: add
CONTENTION_RUIN_FIRE_VERIFY=1 and CONTENTION_RUIN_KIT=<run-14 folder with manifest.json>, and run with -AllowCommandletRendering
instead of -nullrhi; that pass only reads.

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Environment/Ruins/Burnt/T_Lintel, T_AshGrain       the pack's two masks (linear, never streamed)
  /Game/Environment/Ruins/Burnt/M_BurntRuin_<f>[_Dust]     f = render, brick, stone: Codex's graph (its BurnTile scalar picks the
                                                           piece's lintel cell); the battle view puts them on the ruin kit's slots
                                                           from fire stage 3 (AContentionMapView::CharBuilding, ContentionRuinFire)
The graph is Codex's own builder (tools/art/court/ruin_fire_import.py, imported and pointed at this folder, never edited), so the
materials are the ones Codex verified. Nothing under /Game/Bench is touched: the pack's staged Install/Content/Bench copies are not
installed. Every source is checked first: ruin_fire.json against tools/art/court/ruin_fire_release.json, the two PNGs against
ruin_fire.json (Codex's run), and the nine kit textures the materials read against the release's dependency hashes. Nothing is
deleted before that passes.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SOURCE = Path(os.environ.get("CONTENTION_RUIN_FIRE", "D:/Repos/Contention/Saved/Court/Fire1035"))
RELEASE = os.path.join(REPO, "tools", "art", "court", "ruin_fire_release.json")
BUILDER = os.path.join(REPO, "tools", "art", "court", "ruin_fire_import.py")
OUT = "/Game/Environment/Ruins/Burnt"  # ContentionRuinFire::BurntRoot
NAMES = [f"M_BurntRuin_{f}{d}" for f in ("render", "brick", "stone") for d in ("", "_Dust")] + ["T_Lintel", "T_AshGrain"]

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION ruin fire: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """Every source the build reads, before anything is deleted: ruin_fire.json against the release, the two masks against
    ruin_fire.json (Codex's run checks them again), the nine kit textures against the release."""
    with open(RELEASE, encoding="utf-8") as f:
        release = json.load(f)
    got = sha256(SOURCE / "ruin_fire.json")
    if got != release["index_sha256"]:
        raise SystemExit(f"{SOURCE}/ruin_fire.json: sha256 {got} is not ruin_fire_release.json's {release['index_sha256']}")
    with open(SOURCE / "ruin_fire.json", encoding="utf-8") as f:
        masks = json.load(f)["textures"]
    if sorted(masks) != ["T_AshGrain.png", "T_Lintel.png"]:
        raise SystemExit(f"ruin_fire.json textures {sorted(masks)} are not T_AshGrain.png and T_Lintel.png")
    for name, pin in masks.items():
        got = sha256(SOURCE / name)
        if got != pin:
            raise SystemExit(f"{SOURCE}/{name}: sha256 {got} is not ruin_fire.json's {pin}")
    content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    for rel, pin in release["dependency_sha256"].items():
        head, sep, tail = rel.partition("Content/")
        if head or not sep or not tail:
            raise SystemExit(f"ruin_fire_release.json: dependency {rel!r} is not under Content/")
        path = os.path.join(content, tail)
        got = sha256(path)
        if got != pin:
            raise SystemExit(f"{path}: sha256 {got} is not the release's {pin} (the kit textures changed: ask Codex to re-verify)")
    return release


def builder():
    spec = importlib.util.spec_from_file_location("ruin_fire_import", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: its run() is behind __main__
    # A private instance (not in sys.modules), so pointing it at the lane's folder changes nothing anyone else imports.
    module.OUT = OUT
    return module


def main():
    check()
    rf = builder()
    verify = os.environ.get("CONTENTION_RUIN_FIRE_VERIFY") == "1"
    log(f"{SOURCE}: ruin_fire.json, its 2 masks and the 9 kit textures match ruin_fire_release.json")
    if not verify:
        for name in NAMES:  # materials before the masks they read: the editor will not delete a texture still referenced
            path = f"{OUT}/{name}"
            if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
                raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    rf.run(SOURCE, verify)
    for name in NAMES:
        if not eal.does_asset_exist(f"{OUT}/{name}"):
            raise RuntimeError(f"{OUT}/{name} was not built")
    log(f"{len(NAMES)} assets under {OUT} ({'verified' if verify else 'built'})")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION ruin fire: FAILED: {e}")
        raise
