"""Install Codex's folded finish for the bent LTV doors (#1164, Refs #907; tools/art/court/CREASE.md) in the game's own folder.

Two headless runs from the repo root, each under the editor lock, in this order (CREASE.md: build once into an empty folder, then
verify in a second process before any mesh changes):
  set CONTENTION_COURT=<folder>   (Codex's private packs; default: Saved/Court in the main checkout, found through git's common
                                  dir so a lane worktree reads the same packs)
  set CONTENTION_CREASE_PART=build
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_ltv_crease.py"
  set CONTENTION_CREASE_PART=assign
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering -script="<same>"

Writes (Content/ lives in Perforce, never git; folders and names in ltv_crease_rules.py):
  /Game/Units/Vehicles/Crease/T_Fold_<adc|edp>_<key>      the eight fold sheets (linear BC7, clamped, mips)
  /Game/Units/Vehicles/Crease/M_Fold_<adc|edp|char>       the driving paints and the Wreck13 char, each with the fold
  /Game/Units/Vehicles/Crease/MI_<unit>_<body_><key>_bent  the 32 instances, the bent sheet's four corners on each
and, on assign, slot 0 of the 32 bent door meshes only (8 driving in /Game/Units/Vehicles/Doors, 24 wreck in .../Wreck13/Doors).
Whole, broken and missing doors, the carriers and every other slot keep their materials. The battle view hangs a door's mesh on a
pooled component with no override material (ContentionBattleView.cpp PlaceDoorPanels), so the mesh's own slot 0 is what draws.

build: checks the pinned sources, puts any bent mesh that wears one of our instances back on its stock material (deleting an asset
  in this editor is a force delete that nulls its referencers), empties the folder, then runs Codex's crease_import.run() pointed
  at it. Codex's modules are used unedited; their folder globals are pointed at ours only while they run, then put back.
assign: checks the sources again, runs crease_import.run(verify=True) (texture size and flags, parents, every instance's parent,
  sheet and corners; needs rendering for the sizes), resolves all 32 meshes and their instances before changing any, runs Codex's
  crease_probe on the stock meshes in a blank map (each finish changes pixels only inside its projected plate, both heights),
  then sets slot 0, saves, and logs the parents' shader instruction counts. Nothing is changed if any of the 32 is missing.
stock: every bent mesh back on its stock material, the folder kept (the rollback; the "before" side of an A/B). assign puts the
  folds back on.

setup_ltv_doors.py reimports the bent meshes with their stock material; it calls relink() at its end, which puts the instances
back on (a light check: each instance exists with this folder's parent and sheet; the full verify ran when they were built).
"""
import contextlib
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT_TOOLS = os.path.join(REPO, "tools", "art", "court")
RELEASE = os.path.join(COURT_TOOLS, "crease_release.json")
sys.path.insert(0, HERE)
import ltv_crease_rules as rules  # noqa: E402  (this folder: the pure folder and path rules)

PART = os.environ.get("CONTENTION_CREASE_PART", "")
# Per-map actors this project's plugins and nav settings put in every new map (Codex's blank project has none); they draw nothing.
PROJECT_DEFAULTS = {"BuoyancyManager", "AbstractNavData"}
STAGE_DEFAULTS = {"WorldSettings", "Brush", "DefaultPhysicsVolume", "GameplayDebuggerPlayerManager"}  # eject_gpu.blank_stage's own

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION crease: {text}")


def main_checkout():
    """The main checkout's root: a lane worktree's own Saved/ has no Court packs. Falls back to this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    return Path(common).parent


def sources():
    """(plates, folds): Codex's Metal907 sheet corners and the Crease907 folder (sheets and crease.json), both read only. Found
    when a part runs, not at import: setup_ltv_doors.py imports this module for relink(), which reads neither."""
    court = Path(os.environ.get("CONTENTION_COURT") or main_checkout() / "Saved" / "Court")
    return court / "Metal907" / "plates.json", court / "Crease907"


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@contextlib.contextmanager
def codex():
    """Codex's crease and crease_import from tools/art/court, crease_import.ROOT pointed at our folder while the block runs and put
    back after it. crease_probe reads crease_import.ROOT at call time through the module it imports by name, so the shared module
    is the one pointed."""
    if COURT_TOOLS not in sys.path:
        sys.path.insert(0, COURT_TOOLS)
    import crease
    import crease_import
    if crease_import.ROOT != rules.CODEX_ROOT:
        raise RuntimeError(f"crease_import.py has ROOT = {crease_import.ROOT!r}, not {rules.CODEX_ROOT!r}: it changed")
    pairs = list(crease.bindings())
    if len(pairs) != rules.BINDINGS or len({name for name, _, _ in pairs}) != rules.BINDINGS:
        raise RuntimeError(f"crease.bindings() gives {len(pairs)} pairs, expected {rules.BINDINGS} distinct")
    crease_import.ROOT = rules.OUT
    try:
        yield crease, crease_import
    finally:
        crease_import.ROOT = rules.CODEX_ROOT


def check_sources(crease, plates, folds):
    """Every file the build reads, before anything changes: plates.json against crease.PIN, crease.json and the eight sheets against
    crease_release.json, then crease.checked() (crease.json against its pin and each sheet against crease.json)."""
    for path in (plates, folds / "crease.json"):
        if not path.is_file():
            raise SystemExit(f"{path} not found: set CONTENTION_COURT to the folder holding Codex's Court packs")
    with open(RELEASE, encoding="utf-8") as f:
        pins = rules.release_files(json.load(f), crease.PIN, sorted({p for _, _, p in crease.bindings()}))
    got = sha256(plates)
    if got != crease.PIN:
        raise SystemExit(f"{plates}: sha256 {got} is not crease.PIN {crease.PIN}")
    for name, want in sorted(pins.items()):
        path = folds / name
        if not path.is_file() or sha256(path) != want:
            raise SystemExit(f"{path}: missing or not crease_release.json's {want}")
    crease.checked(folds)
    log(f"{plates} and {folds}: every file matches its pin")


def load(path, kind):
    asset = eal.load_asset(path)
    return asset if isinstance(asset, kind) else None


def resolve(crease, *, instances):
    """[(mesh, stock material, instance or None)] for all 32 bent meshes, or SystemExit before anything is changed. Slot 0 must
    wear the stock material or an asset of our folder; nothing else is accepted (a hand edit or another pack's finish)."""
    out = []
    for name, side, _ in crease.bindings():
        path = rules.mesh_path(name, side)
        mesh = load(path, unreal.StaticMesh)
        if not mesh:
            raise SystemExit(f"{path} is not a static mesh: run setup_ltv_doors.py first (no slot was changed)")
        stock = load(rules.stock_path(name, side), unreal.MaterialInterface)
        if not stock:
            raise SystemExit(f"{rules.stock_path(name, side)} is missing (no slot was changed)")
        mi = None
        if instances:
            mi = load(rules.instance_path(name), unreal.MaterialInstanceConstant)
            if not mi:
                raise SystemExit(f"{rules.instance_path(name)} is missing: run the build part first (no slot was changed)")
        now = mesh.get_material(0)
        now_path = now.get_path_name().split(".")[0] if now else ""
        if now != stock and not now_path.startswith(rules.OUT + "/"):
            raise SystemExit(f"{path}: slot 0 wears {now_path or None}, neither {rules.stock_path(name, side)} nor one of "
                             f"{rules.OUT} (no slot was changed)")
        out.append((mesh, stock, mi))
    return out


def set_slot0(rows, pick):
    """Slot 0 of each mesh to pick(stock, mi), saved (marked dirty first, saved even if the editor thinks it clean); only the meshes
    that change. Returns the count changed."""
    changed = 0
    for mesh, stock, mi in rows:
        want = pick(stock, mi)
        if mesh.get_material(0) != want:
            mesh.modify(True)
            mesh.set_material(0, want)
            if not eal.save_loaded_asset(mesh, False):
                raise RuntimeError(f"cannot save {mesh.get_path_name()}")
            changed += 1
    for mesh, stock, mi in rows:
        if mesh.get_material(0) != pick(stock, mi):
            raise RuntimeError(f"{mesh.get_path_name()}: slot 0 is {mesh.get_material(0)} after the change")
    return changed


def build():
    """A failure after the deletes (in kit.run or the count) leaves the bent meshes on their stock material, already saved by the
    set_slot0 above them, and a partial folder that nothing draws: run build again (it accepts stock and empties the folder)."""
    plates, folds = sources()
    with codex() as (crease, kit):
        check_sources(crease, plates, folds)
        rows = resolve(crease, instances=False)
        back = set_slot0(rows, lambda stock, mi: stock)
        if back:
            log(f"{back} bent meshes put back on their stock material before the rebuild")
        if eal.does_directory_exist(rules.OUT):
            for path in eal.list_assets(rules.OUT, recursive=True, include_folder=False):
                if not path.startswith(rules.OUT + "/") or not eal.delete_asset(path.split(".")[0]):
                    raise RuntimeError(f"cannot delete {path}")
            if not eal.delete_directory(rules.OUT) or eal.does_directory_exist(rules.OUT):
                raise RuntimeError(f"{rules.OUT} could not be removed")
        kit.run(plates, folds)   # Codex's build into the empty folder (it refuses one that exists)
        made = eal.list_assets(rules.OUT, recursive=True, include_folder=False)
        if len(made) != rules.BINDINGS + 3 + 8:
            raise RuntimeError(f"{rules.OUT} holds {len(made)} assets, expected {rules.BINDINGS} instances, 3 parents, 8 sheets")
    log(f"built {len(made)} assets in {rules.OUT}; run CONTENTION_CREASE_PART=assign in a new process to verify and assign")


def blank_stage():
    """eject_gpu.blank_stage (crease_probe's stage check) for this project: a new /Temp/Untitled map, the editor world, holding only
    the engine's default actors, one of each, plus PROJECT_DEFAULTS. Any other actor fails."""
    world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    if not world or not world.get_path_name().startswith("/Temp/Untitled"):
        raise RuntimeError(f"no blank map: {world.get_path_name() if world else None}")
    if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world() != world:
        raise RuntimeError("the blank map is not the editor world")
    seen = set()
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
        kind = actor.get_class().get_name()
        if kind not in STAGE_DEFAULTS | PROJECT_DEFAULTS or kind in seen:
            raise RuntimeError(f"blank map is occupied by {actor.get_path_name()}")
        seen.add(kind)
    return world, unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def probe(rows, plates, folds, scored_root=None):
    """Codex's crease_probe on the stock meshes, with our blank_stage in place of eject_gpu's for the call. Slot 0 is set to stock
    in memory only (nothing is saved here); each mesh's slot 0 and crease_probe.blank_stage are put back after it, also on failure.
    scored_root: the marked folds' folder (#1174, setup_ltv_marks.py verify), probed with the folds (DENTS.md)."""
    was = [(mesh, mesh.get_material(0)) for mesh, _, _ in rows]
    for mesh, stock, _ in rows:
        if mesh.get_material(0) != stock:
            mesh.set_material(0, stock)
    import crease_probe
    theirs = crease_probe.blank_stage
    crease_probe.blank_stage = blank_stage
    try:
        # logs CREASE (wreck, height) count/min/median/max of pixels changed; with scored_root also SCORED visible strikes
        crease_probe.run(plates, folds, scored_root=scored_root)
    finally:
        crease_probe.blank_stage = theirs
        for mesh, material in was:
            if mesh.get_material(0) != material:
                mesh.set_material(0, material)


def shader_stats():
    """Pixel shader instructions of the stock parents and the folds (Codex measured 214 -> 318 driving, 196 -> 301 char in his
    project): the cost of the fold where a bent door draws."""
    paths = [rules.stock_path(f"SM_{f}_ltv_neg_front_bent", f) for f in rules.FACTIONS] + [rules.WRECK_CHAR] + \
        [rules.parent_path(side) for side in rules.FACTIONS + ("char",)]
    for path in paths:
        mat = load(path, unreal.MaterialInterface)
        stats = unreal.MaterialEditingLibrary.get_statistics(mat) if mat else None
        if stats is None:
            log(f"{path}: no statistics")
            continue
        log(f"{path}: {stats.get_editor_property('num_pixel_shader_instructions')} pixel / "
            f"{stats.get_editor_property('num_vertex_shader_instructions')} vertex shader instructions, "
            f"{stats.get_editor_property('num_samplers')} samplers")


def assign():
    plates, folds = sources()
    with codex() as (crease, kit):
        check_sources(crease, plates, folds)
        kit.run(plates, folds, verify=True)   # Codex's verify: sheets, parents, instances, corners
        rows = resolve(crease, instances=True)
        probe(rows, plates, folds)
        changed = set_slot0(rows, lambda stock, mi: mi)
    log(f"slot 0 of {len(rows)} bent meshes wears its fold ({changed} saved)")
    shader_stats()


def stock():
    with codex() as (crease, _):
        rows = resolve(crease, instances=False)
        changed = set_slot0(rows, lambda stock, mi: stock)
    log(f"{changed} of {len(rows)} bent meshes put back on their stock material")


def relink():
    """After setup_ltv_doors.py reimported the kit: put the built instances back on the bent meshes. Does nothing if the folder was
    never built. A light check only (each instance's parent and sheet), as assign() ran the full verify when the folder was made."""
    if not eal.does_directory_exist(rules.OUT):
        log(f"{rules.OUT} not built: the bent doors keep their stock material")
        return 0
    with codex() as (crease, _):
        rows = resolve(crease, instances=True)
        for (name, side, pattern), (_, _, mi) in zip(crease.bindings(), rows):
            parent = mi.get_editor_property("parent")
            fold = unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(mi, "Fold")
            want = rules.parent_path(side)
            if (not parent or parent.get_path_name().split(".")[0] != want or not fold
                    or fold.get_path_name().split(".")[0] != f"{rules.OUT}/T_Fold_{pattern}"):
                raise SystemExit(f"{mi.get_path_name()}: parent {parent} / sheet {fold} not this folder's (no slot was changed)")
        changed = set_slot0(rows, lambda stock, mi: mi)
    log(f"relinked {changed} of {len(rows)} bent meshes to their fold")
    return changed


def main():
    if PART == "build":
        build()
    elif PART == "assign":
        assign()
    elif PART == "stock":
        stock()
    else:
        raise SystemExit(f"CONTENTION_CREASE_PART={PART!r}: expected build, assign or stock")
    print(f"CONTENTION crease ready ({PART})")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION crease: FAILED: {e}")
        raise
