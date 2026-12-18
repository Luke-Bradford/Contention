"""Build Codex's tank gun dust and gas volumes (#1081, Part of #904; tools/art/court/MUZZLE.md) for the battle view.

Run headless from the repo root under the editor lock:
  set CONTENTION_BORE=D:/Repos/Contention/Saved/Court/Bore1081   (Codex's private pack; this is the default)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_bore.py"
The build pass checks the volumes' built sizes and the materials' flags (Codex's run(folder, False)). Codex's verify pass (the
materials' parameter names and the textures they read) needs compiled shaders: add CONTENTION_BORE_VERIFY=1 and run with
-AllowCommandletRendering instead of -nullrhi; that pass only reads.

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Fx/Bore/T_Bed            the neutral 256 x 256 R8 ground atlas (linear grey, no mips, never streamed); the battle view
                                 puts its own transient atlas on the Lift material's GroundAtlas parameter
  /Game/Fx/Bore/T_Lift, V_Lift   the dust field: a 64-frame 3D flipbook (4 x 4 x 4 tiles of 128 x 128 x 12 voxels)
  /Game/Fx/Bore/T_Jet, V_Jet     the muzzle gas: 64 frames of 64 x 32 x 32 voxels
  /Game/Fx/Bore/M_Lift, M_Jet    translucent unlit volume marchers for instanced 100 cm cubes, 17 and 12 per-instance floats
                                 (tools/art/court/muzzle.py COMMON + HEIGHTS); ContentionBore and ContentionVfxComponent draw them
The graph is Codex's own builder (tools/art/court/muzzle_import.py, loaded as a private module and pointed at this folder, never
edited), so the materials are the ones Codex verified. Nothing under /Game/Bench and no existing /Game/Fx package is touched: the
pack's staged Install/Content/Bench copies are not installed. bore.json is checked against tools/art/court/muzzle_release.json and
the three PNGs against bore.json before anything is deleted.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SOURCE = Path(os.environ.get("CONTENTION_BORE", "D:/Repos/Contention/Saved/Court/Bore1081"))
RELEASE = os.path.join(REPO, "tools", "art", "court", "muzzle_release.json")
BUILDER = os.path.join(REPO, "tools", "art", "court", "muzzle_import.py")
OUT = "/Game/Fx/Bore"  # ContentionBore::LiftMaterialPath / JetMaterialPath
# Delete order: the materials before the volumes and textures they read, the volumes before their source textures (the editor
# will not delete an asset still referenced).
NAMES = ["M_Lift", "M_Jet", "V_Lift", "V_Jet", "T_Lift", "T_Jet", "T_Bed"]

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION bore: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """Every source the build reads, before anything is deleted: bore.json against the release pin, the PNGs against bore.json
    (Codex's run() checks both again)."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)["sha256"]
    got = sha256(SOURCE / "bore.json")
    if got != pins["bore.json"]:
        raise SystemExit(f"{SOURCE}/bore.json: sha256 {got} is not muzzle_release.json's {pins['bore.json']}")
    with open(SOURCE / "bore.json", encoding="utf-8") as f:
        records = json.load(f)
    for name in ("Lift", "Jet", "Bed"):
        png = SOURCE / f"T_{name}.png"
        got = sha256(png)
        if got != records[name]["sha256"] or got != pins[f"T_{name}.png"]:
            raise SystemExit(f"{png}: sha256 {got} is not bore.json's {records[name]['sha256']}")


def builder():
    spec = importlib.util.spec_from_file_location("muzzle_import", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: its run() is behind __main__
    # A private instance (not in sys.modules), so pointing it at the lane's folder changes nothing anyone else imports. The
    # folder is a module global (read by make() and run()) and a keyword-only default of upload(), volume() and make().
    module.ROOT = OUT
    for fn in (module.upload, module.volume, module.make):
        if not fn.__kwdefaults__ or "root" not in fn.__kwdefaults__:
            raise RuntimeError(f"{BUILDER}: {fn.__name__}() has no keyword-only 'root' default; muzzle_import.py changed")
        fn.__kwdefaults__["root"] = OUT
    return module


def main():
    check()
    log(f"{SOURCE}: bore.json and its three PNGs match muzzle_release.json")
    bore = builder()
    verify = os.environ.get("CONTENTION_BORE_VERIFY") == "1"
    if not verify:
        for name in NAMES:
            path = f"{OUT}/{name}"
            if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
                raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    bore.run(SOURCE, verify)
    for name in NAMES:
        if not eal.does_asset_exist(f"{OUT}/{name}"):
            raise RuntimeError(f"{OUT}/{name} was not built")
    log(f"{len(NAMES)} assets under {OUT} ({'verified' if verify else 'built'})")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION bore: FAILED: {e}")
        raise
