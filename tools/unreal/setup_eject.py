"""Build Codex's surface impact bursts (#1116, Part of #904; tools/art/court/EJECT.md) for HE hits on dry soil and asphalt.

Run headless from the repo root under the editor lock, with rendering (Codex's checks read the volumes' GPU size and, on the verify
pass, the materials' compiled texture lists; both are empty under -nullrhi):
  set CONTENTION_EJECT=<folder>   (the Bake folder of Codex's private Eject904 pack; default: Saved/Court/Eject904/Bake in the main
                                  checkout, found through git's common dir so a lane worktree reads the same pack)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_eject.py"

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these, per cue (road, verge):
  /Game/Fx/Eject/T_<cue>, V_<cue>      the 2D atlas and the 512 x 512 x 48 dust volume made from it (linear, masks, no mips)
  /Game/Fx/Eject/T_<cue>Bed            the deposit atlas the volume material reads (Fallout)
  /Game/Fx/Eject/M_<cue>               translucent unlit volume march for an instanced 100 cm cube, ten per-instance floats
                                       (ContentionEject::RoadMaterialPath / VergeMaterialPath)
  /Game/Fx/Eject/M_Chip_<cue>          the opaque fragment material (two per-instance floats: AgeS, Seed)
  /Game/Fx/Eject/SM_<cue>              the 160 fragments, 2,880 triangles, wearing M_Chip_<cue> (ContentionEject::RoadChipsPath ...)

The graphs and imports are Codex's own (tools/art/court/eject_import.py, loaded as a private module and pointed at this folder,
never edited): its run() checks the eight bake files against eject_release.json, builds, and checks the volumes, flags and
fragment pivots; run(verify=True) then checks each material's controls and textures. Nothing under /Game/Bench is touched: the
pack's Install/Content/Bench copies are not installed. The bake files are checked against the pins here too, before anything is
deleted. After the build, each mesh's resting pivots (its landing UVs) are compared with ContentionEjectTable.inl's, which the
battle view tests the ground with.
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")
RELEASE = os.path.join(COURT, "eject_release.json")
TABLE = os.path.join(REPO, "Source", "Contention", "Private", "ContentionEjectTable.inl")
OUT = "/Game/Fx/Eject"  # ContentionEject::*Path
CODEX_ROOT = "/Game/Bench/Court/Eject"
CUES = ("road", "verge")
# Delete order: each mesh before the chip material it wears, each volume material before the volume and atlas it reads, the
# volume before its source atlas (the editor will not delete an asset still referenced).
KINDS = ("SM_{}", "M_Chip_{}", "M_{}", "V_{}", "T_{}", "T_{}Bed")
NAMES = [kind.format(cue) for cue in CUES for kind in KINDS]
PIVOT_TOLERANCE_CM = 1.0  # the table's 0.01 cm rounding and the mesh's UV precision
FBX_FLAG = "Interchange.FeatureFlags.Import.FBX"
PIVOT_LINE = re.compile(r"\tFVector2f\((-?[0-9.]+)f, (-?[0-9.]+)f\),")

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION eject: {text}")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    return Path(common).parent


SOURCE = Path(os.environ.get("CONTENTION_EJECT") or main_checkout() / "Saved" / "Court" / "Eject904" / "Bake")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """Every bake file the build reads, before anything is deleted: each against the release pin."""
    with open(RELEASE, encoding="utf-8") as f:
        pins = json.load(f)["bake"]
    if not pins:
        raise SystemExit(f"{RELEASE}: no bake pins")
    for name, want in sorted(pins.items()):
        path = SOURCE / name
        if not path.is_file():
            # The pack is Codex's private delivery (not in git): set CONTENTION_EJECT to where it is on this machine.
            raise SystemExit(f"{path} not found: set CONTENTION_EJECT to the Bake folder of Codex's Eject904 pack")
        got = sha256(path)
        if got != want:
            raise SystemExit(f"{path}: sha256 {got} is not eject_release.json's {want}")


def builder():
    """Codex's eject_import as a private instance (not in sys.modules) pointed at OUT. It imports eject, muzzle_import and
    ruin_fire_import by name, so the court folder goes on sys.path; their folders are passed in as arguments, never changed."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location("contention_eject_import", os.path.join(COURT, "eject_import.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and functions only: nothing runs on import
    # The folder is the module global ROOT (read by run(), _build() and check()) and a keyword-only default of solid() and
    # import_chips(), bound when they were defined.
    if getattr(module, "ROOT", None) != CODEX_ROOT:
        raise RuntimeError(f"eject_import.py has no ROOT = '{CODEX_ROOT}': it changed")
    module.ROOT = OUT
    for fn in (module.solid, module.import_chips):
        if not fn.__kwdefaults__ or fn.__kwdefaults__.get("root") != CODEX_ROOT:
            raise RuntimeError(f"eject_import.py: {fn.__name__}() has no keyword-only root default; it changed")
        fn.__kwdefaults__["root"] = OUT
    if tuple(module.CUES) != CUES:
        raise RuntimeError(f"eject_import.py's cues are {module.CUES}, not {CUES}")
    return module


def table_pivots():
    """ContentionEjectTable.inl's pivots by cue (cm, UE local axes), in file order: road then verge."""
    with open(TABLE, encoding="utf-8") as f:
        text = f.read()
    out = {}
    for cue in CUES:
        block = text.split(f"GEject{cue.capitalize()}Pivots[] = {{", 1)
        if len(block) != 2:
            raise RuntimeError(f"{TABLE}: no {cue} pivots")
        rows = PIVOT_LINE.findall(block[1].split("};", 1)[0])
        out[cue] = [(float(x), float(y)) for x, y in rows]
        if len(out[cue]) != 160:
            raise RuntimeError(f"{TABLE}: {len(out[cue])} {cue} pivots, not 160")
    return out


def confirm_pivots():
    """Each mesh's resting pivots, from its landing UVs (eject.py MOVE: land = (Landing - .5) * 1600), are the table's."""
    want = table_pivots()
    for cue in CUES:
        mesh = eal.load_asset(f"{OUT}/SM_{cue}")
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f"{OUT}/SM_{cue} is not a static mesh")
        _, _, _, uvs, _ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
        landed = {(round(1600.0 * (p.x - 0.5), 1), round(1600.0 * (p.y - 0.5), 1)) for p in uvs}
        worst = 0.0
        for x, y in want[cue]:
            near = min(max(abs(x - lx), abs(y - ly)) for lx, ly in landed)
            worst = max(worst, near)
        if worst > PIVOT_TOLERANCE_CM:
            raise RuntimeError(f"SM_{cue}: a table pivot is {worst:.2f} cm from every landing in the mesh (Y sign?)")
        log(f"SM_{cue}: {len(landed)} landings, every table pivot within {worst:.2f} cm of one")


def main():
    check()
    log(f"{SOURCE}: the bake matches eject_release.json")
    eject = builder()
    for name in NAMES:
        path = f"{OUT}/{name}"
        if eal.does_asset_exist(path) and (not eal.delete_asset(path) or eal.does_asset_exist(path)):
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")
    # Codex's run() refuses an existing folder: the emptied folder goes too (every asset in it was deleted above).
    if eal.does_directory_exist(OUT) and (not eal.delete_directory(OUT) or eal.does_directory_exist(OUT)):
        raise RuntimeError(f"{OUT} could not be removed (something else in it?)")
    # EJECT.md: the fragments go through the legacy FBX importer (Interchange.FeatureFlags.Import.FBX=0), whose options
    # eject_import.import_chips sets; the project's own setting is put back afterwards, and only if this changed it.
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    was = unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG)
    try:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 0")
            if unreal.SystemLibrary.get_console_variable_bool_value(FBX_FLAG):
                raise RuntimeError(f"could not turn {FBX_FLAG} off for the fragment import")
        eject.run(SOURCE, False)  # builds, then checks volumes, flags and pivots
    finally:
        if was:
            unreal.SystemLibrary.execute_console_command(world, f"{FBX_FLAG} 1")
    eject.run(SOURCE, True)   # Codex's verify pass: controls and textures of each material
    for name in NAMES:
        if not eal.does_asset_exist(f"{OUT}/{name}"):
            raise RuntimeError(f"{OUT}/{name} was not built")
    confirm_pivots()
    log(f"{len(NAMES)} assets under {OUT} built and checked")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION eject: FAILED: {e}")
        raise
