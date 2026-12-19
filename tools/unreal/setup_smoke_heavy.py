"""Give the shell's lingering smoke texture /Game/Fx/Textures/T_FxSmokeHeavy a different source image, in place (#1163, Part of #904).

The texture-only trial of Codex's Billow904 smoke (tools/art/court/BILLOW.md, "Unreal handoff"): the new smoke_heavy.png goes into
the existing texture asset; its grid, pivot, tint, particle count and lifetime (NS_FxShellImpact, tools/unreal/build_vfx.py) are
not touched, and neither are the original Combat textures in Saved/Court/Combat. The same script puts the original back.

Run headless from the repo root under the editor lock:
  set CONTENTION_SMOKE_HEAVY=billow    (or combat: the original Combat/Import image; default billow)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_smoke_heavy.py"

Both sources are checked against Codex's pins before the asset changes: Billow904's smoke_heavy.png against billow_release.json,
the original against Combat/Import/combat.json (itself pinned in billow_release.json), as tools/art/court/billow_kit.py does. The
packs are Codex's private deliveries in the main checkout's Saved/Court (found through git's common dir, so a lane worktree reads
the same files). The texture is reimported over itself, never deleted (a delete would clear the material's reference to it): its
size must stay 2048 x 2048 (8 x 8 tiles of 256 px, both images) and its settings (sRGB, compression, mips, LOD group, streaming,
filter, address) must come back unchanged, or the script fails and says which.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
RELEASE = os.path.join(REPO, "tools", "art", "court", "billow_release.json")
ASSET = "/Game/Fx/Textures/T_FxSmokeHeavy"  # build_vfx.py TEXTURES
FILE = "smoke_heavy.png"
SIZE = 2048
SETTINGS = ("srgb", "compression_settings", "mip_gen_settings", "lod_group", "never_stream", "filter", "address_x", "address_y")
CHOICES = ("billow", "combat")


def log(text):
    unreal.log(f"CONTENTION smoke_heavy: {text}")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    # A checkout's common dir is <checkout>/.git; anything else (a bare repo, a custom git dir) has no checkout beside it.
    return common.parent if common.name == ".git" else Path(REPO)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def source(choice, court):
    """The pinned image for a choice: (path, sha256). Raises before anything changes if a file is missing or not the pinned one."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)
    if choice == "billow":
        path, want = court / "Billow904" / FILE, pins["sha256"][FILE]
    else:
        index = court / "Combat" / "Import" / "combat.json"
        if not index.is_file() or sha256(index) != pins["combat"]:
            raise SystemExit(f"{index}: missing or not billow_release.json's pinned Combat index")
        with open(index, encoding="utf-8") as f:
            want = json.load(f)["textures"][FILE]
        path = court / "Combat" / "Import" / "Textures" / FILE
    if not path.is_file():
        raise SystemExit(f"{path} not found (Codex's private pack, in the main checkout's Saved/Court)")
    got = sha256(path)
    if got != want:
        raise SystemExit(f"{path}: sha256 {got} is not the pinned {want}")
    return path, got


def settings(tex):
    return {name: tex.get_editor_property(name) for name in SETTINGS}


def main():
    choice = (os.environ.get("CONTENTION_SMOKE_HEAVY") or "billow").strip().lower()
    if choice not in CHOICES:
        raise SystemExit(f"CONTENTION_SMOKE_HEAVY={choice!r}: one of {', '.join(CHOICES)}")
    path, digest = source(choice, main_checkout() / "Saved" / "Court")
    eal = unreal.EditorAssetLibrary
    tex = eal.load_asset(ASSET)
    if not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"{ASSET} is not a texture: run tools/unreal/build_vfx.py first")
    before = settings(tex)
    task = unreal.AssetImportTask()
    task.filename = str(path)
    task.destination_path = ASSET.rsplit("/", 1)[0]
    task.destination_name = ASSET.rsplit("/", 1)[1]
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = False  # keep the asset's own settings
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = eal.load_asset(ASSET)
    if not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"{ASSET}: the reimport of {path} left no texture")
    after = settings(tex)
    changed = [f"{k}: {before[k]} -> {after[k]}" for k in SETTINGS if before[k] != after[k]]
    if changed:
        raise RuntimeError(f"{ASSET}: the reimport changed its settings ({'; '.join(changed)}); not saved")
    width, height = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
    if (width, height) != (SIZE, SIZE):
        raise RuntimeError(f"{ASSET}: {width} x {height} after the reimport, not {SIZE} x {SIZE}; not saved")
    eal.set_metadata_tag(tex, "ContentionSourceSha256", digest)  # which image it holds (the import's own hash is not readable here)
    if not eal.save_loaded_asset(tex, False):
        raise RuntimeError(f"{ASSET}: save failed")
    log(f"{ASSET} now from {choice}: {path} (sha256 {digest}), {width} x {height}, settings kept "
        f"({', '.join(f'{k}={before[k]}' for k in SETTINGS)})")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION smoke_heavy: FAILED: {e}")
        raise
