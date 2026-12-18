"""Build Codex's window fire (#1105: Soot1035, tools/art/court/HEARTH.md) and fallen-roof fire (Gable1035, GABLE.md) for burning
buildings, in the lane's own folders.

Run headless from the repo root under the editor lock, after setup_ruins.py (M_Streak reads the kit's T_Ruin_* textures), with
rendering (the builders read the volumes' built sizes and, on their checks, the materials' compiled texture lists; both are empty
under -nullrhi):
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_hearth.py"
The packs are Codex's private deliveries (not in git): Saved/Court/Soot1035 and Gable1035 in the main checkout, found through
git's common dir so a lane worktree reads the same packs; CONTENTION_HEARTH and CONTENTION_GABLE override.

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Fx/Hearth/T_Embers, V_Hearth   the opening fire's slice sheet and its 192 x 128 x 192 volume (64 fields)
  /Game/Fx/Hearth/T_Streak             the 2048 x 2048 soot masks, one tile per kit opening
  /Game/Fx/Hearth/M_Hearth             the fire volume inside a ruin kit opening (ContentionHearth::HoleMaterialPath)
  /Game/Fx/Hearth/M_HearthPane         the fire behind a procedural window panel, with its soot (PaneMaterialPath)
  /Game/Fx/Hearth/M_Streak_<f>         f = render, brick, stone: a kit wall's opaque slot in fire stages 1-2 (soot, edge light)
  /Game/Fx/Gable/T_Gable, V_Gable      the fallen-roof fire's slice sheet and its 256 x 192 x 128 volume
  /Game/Fx/Gable/T_GableBed            the timbers' contact atlas
  /Game/Fx/Gable/M_Gable               the fire among a fallen roof bay's timbers (ContentionHearth::GableMaterialPath)

The graphs are Codex's own builders (tools/art/court/hearth_import.py and gable_import.py, loaded as private modules, their ROOT
pointed at these folders, never edited), so the materials are the ones Codex verified; each builder's verify pass then runs on
the copies. Nothing under /Game/Bench is touched: the packs' Install/Content/Bench copies are not installed. Every source is
checked before anything is deleted: hearth.json and gable.json against their release pins, the four PNGs against them, and the
nine kit textures M_Streak reads against ruin_fire_release.json's dependency hashes.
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


HEARTH = Path(os.environ.get("CONTENTION_HEARTH") or main_checkout() / "Saved" / "Court" / "Soot1035")
GABLE = Path(os.environ.get("CONTENTION_GABLE") or main_checkout() / "Saved" / "Court" / "Gable1035")
HEARTH_OUT = "/Game/Fx/Hearth"  # ContentionHearth::HoleMaterialPath, PaneMaterialPath, StreakRoot
GABLE_OUT = "/Game/Fx/Gable"    # ContentionHearth::GableMaterialPath
CODEX_HEARTH = "/Game/Bench/Court/Hearth"
CODEX_GABLE = "/Game/Bench/Court/Gable"
FAMILIES = ("render", "brick", "stone")
# Delete order: the materials before the volumes and textures they read, a volume before its source sheet (the editor will not
# delete an asset still referenced).
HEARTH_NAMES = ["M_Hearth", "M_HearthPane"] + [f"M_Streak_{f}" for f in FAMILIES] + ["V_Hearth", "T_Embers", "T_Streak"]
GABLE_NAMES = ["M_Gable", "V_Gable", "T_Gable", "T_GableBed"]

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION hearth: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def release(name):
    with open(os.path.join(COURT, name), encoding="utf-8") as f:
        return json.load(f)


def check_pack(folder, index, pins, env):
    """index (hearth.json / gable.json) against its release pin, and the PNGs it lists against it."""
    path = folder / index
    if not path.is_file():
        raise SystemExit(f"{path} not found: set {env} to the folder holding Codex's pack")
    got = sha256(path)
    if got != pins[index]:
        raise SystemExit(f"{path}: sha256 {got} is not the release's {pins[index]}")
    with open(path, encoding="utf-8") as f:
        textures = json.load(f)["textures"]
    for name, pin in textures.items():
        got = sha256(folder / name)
        if got != pin or pins.get(name, pin) != pin:
            raise SystemExit(f"{folder / name}: sha256 {got} is not {index}'s {pin}")
    return sorted(textures)


def check():
    """Every source the builds read, before anything is deleted."""
    hearth = check_pack(HEARTH, "hearth.json", release("hearth_release.json")["sha256"], "CONTENTION_HEARTH")
    gable = check_pack(GABLE, "gable.json", release("gable_release.json")["sha256"], "CONTENTION_GABLE")
    if hearth != ["T_Embers.png", "T_Streak.png"] or gable != ["T_Gable.png", "T_GableBed.png"]:
        raise SystemExit(f"the packs list {hearth} and {gable}: the builders read other textures")
    content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    for rel, pin in release("ruin_fire_release.json")["dependency_sha256"].items():
        head, sep, tail = rel.partition("Content/")
        if head or not sep or not tail:
            raise SystemExit(f"ruin_fire_release.json: dependency {rel!r} is not under Content/")
        got = sha256(os.path.join(content, tail))
        if got != pin:
            raise SystemExit(f"{tail}: sha256 {got} is not the release's {pin} (the kit textures changed: ask Codex to re-verify)")


def private(name, codex_root, out):
    """Codex's builder `name` from the court folder as a private instance (not in sys.modules), its ROOT pointed at `out`:
    changing its globals changes nothing anyone else imports. Its helpers (hearth_shader, gable, ruin_fire_import) are only read."""
    spec = importlib.util.spec_from_file_location(f"contention_{name}", os.path.join(COURT, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: run() is behind __main__
    if getattr(module, "ROOT", None) != codex_root:
        raise RuntimeError(f"{name}.py has no ROOT = '{codex_root}': it changed")
    module.ROOT = out
    return module


def rebuild(module, folder, out, names):
    for name in names:
        path = f"{out}/{name}"
        if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    module.run(folder, False)  # made and checked
    module.run(folder, True)   # Codex's verify pass: settings, controls and the textures each material reads
    for name in names:
        if not eal.does_asset_exist(f"{out}/{name}"):
            raise RuntimeError(f"{out}/{name} was not built")
    log(f"{len(names)} assets under {out} built and checked")


def main():
    check()
    log(f"{HEARTH} and {GABLE}: hearth.json, gable.json, their 4 textures and the 9 kit textures match the releases")
    rebuild(private("hearth_import", CODEX_HEARTH, HEARTH_OUT), HEARTH, HEARTH_OUT, HEARTH_NAMES)
    rebuild(private("gable_import", CODEX_GABLE, GABLE_OUT), GABLE, GABLE_OUT, GABLE_NAMES)
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION hearth: FAILED: {e}")
        raise
