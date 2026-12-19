"""Build Codex's roof smoke column (#1106, follow-up to #1035; tools/art/court/ROOF_SMOKE.md and PLUME.md) for burning buildings.

Run headless from the repo root under the editor lock, with rendering (the builder reads the volume's built size and, on the
check, the materials' compiled texture lists; both are empty under -nullrhi):
  set CONTENTION_COLUMN=<folder>   (Codex's private Roof1035 pack; default: Saved/Court/Roof1035 in the main checkout, found
                                  through git's common dir so a lane worktree reads the same pack)
  set CONTENTION_COLUMN_CHECK=1    (optional: change nothing, only check what is there: the run after an editor restart)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -AllowCommandletRendering
      -script="<worktree>/tools/unreal/setup_roof_column.py"

Writes (Content/ lives in Perforce, never git):
  /Game/Fx/RoofSmoke/T_RoofSlices  the 2D slice sheet (3072 x 3072 RGBA: 16 x 16 tiles of 192 x 192, linear, masks, no mips): the
                                   volume's source
  /Game/Fx/RoofSmoke/V_RoofSmoke   the 192 x 192 x 256 volume (4 x 4 x 4 fields of 48 x 48 x 64), bilinear, never streamed
  /Game/Fx/RoofSmoke/M_RoofSmoke   Codex's first column material (PLUME.md's comparison: Contention.RoofColumn 2)
  /Game/Fx/RoofSmoke/M_RoofPlume   the steadier column material (#1095): what burning buildings draw (ContentionRoofColumn::
                                   PlumeMaterialPath, Contention.RoofColumn 1)
Both materials are translucent, unlit, two-sided, no depth test (they clip against the scene depth themselves), for instanced
100 cm cubes with ROOF_SMOKE.md's eleven per-instance floats.

A re-run deletes and rebuilds the two materials only. The sheet and the volume are shared: other materials read the volume
(Codex's hull fire, HULL_FIRE.md, reuses V_RoofSmoke), and the editor's delete is a force delete (EditorAssetSubsystem::
DeleteAsset calls ObjectTools::ForceDeleteObjects), which would leave every such material with a null texture. So they are never
deleted (#1162): each carries the sha256 of the PNG it was built from (metadata tag ContentionSourceSha256); when that is the
pinned PNG they are left exactly as they are (not even saved), otherwise the sheet is re-imported and the volume re-set in place,
the same objects in the same packages. A material is deleted only when nothing outside this list references it. At the end every
package that references the volume must load and read it.

The graphs are Codex's own builders (tools/art/court/column_import.py and plume.py, loaded as private modules and pointed at this
folder, never edited): column_import.new_volume() makes a missing sheet and volume, column_import.make() the materials (M_RoofPlume
with plume.py's march, exactly as plume_import.run() composes it; plume_import itself imports column_import by name with the
/Game/Bench folder, so it is not called), column_import.run(verify=True) checks them. Nothing under /Game/Bench is touched: the
pack's Install/Content/Bench copies are not installed. column.json and T_RoofSlices.png are checked against
tools/art/court/column_release.json before anything is changed (column_import.run checks them again).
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
CHECK_ONLY = os.environ.get("CONTENTION_COLUMN_CHECK") == "1"
RELEASE = os.path.join(COURT, "column_release.json")
OUT = "/Game/Fx/RoofSmoke"  # ContentionRoofColumn::PlumeMaterialPath / SmokeMaterialPath
CODEX_BASE = "/Game/Bench/Court/RoofSmoke"
PLUME = "M_RoofPlume"
SHEET_PNG = "T_RoofSlices.png"
# Rebuilt on every run: the materials (nothing but the C++ paths should name them).
MATERIALS = [PLUME, "M_RoofSmoke"]
# Kept across runs (column_import.SHEET, column_import.FIELD; builders() checks the names): never deleted.
SHARED = ["T_RoofSlices", "V_RoofSmoke"]
SOURCES = ["column.json", SHEET_PNG]  # what the build reads from the pack
TAG = "ContentionSourceSha256"  # on both shared assets: the sha256 of the PNG they were built from

eal = unreal.EditorAssetLibrary


def log(text):
    unreal.log(f"CONTENTION roof column: {text}")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check():
    """The sources the build reads, before anything is changed: each against the release pin. Returns the pins."""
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
    return pins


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
    if [getattr(column, "SHEET", None), getattr(column, "FIELD", None)] != SHARED or getattr(column, "NAME", None) not in MATERIALS:
        raise RuntimeError("column_import.py's SHEET / FIELD / NAME changed: update SHARED and MATERIALS")
    column.BASE = OUT
    plume = private("plume")
    if not (isinstance(getattr(plume, "MARCH", None), str) and isinstance(getattr(plume, "STOP", None), str)):
        raise RuntimeError("plume.py has no MARCH / STOP programs: it changed")
    return column, plume


def package_file(name):
    """The .uasset on disk of OUT/name (None if missing): its bytes show whether a run left the asset alone."""
    content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    path = os.path.join(content, OUT.replace("/Game/", "", 1), f"{name}.uasset")
    return path if os.path.isfile(path) else None


def file_sha(name):
    path = package_file(name)
    return sha256(path)[:16] if path else "missing"


def outside_referencers(name, deleting):
    """Packages referencing OUT/name other than the ones this run deletes."""
    mine = {f"{OUT}/{n}" for n in deleting}
    return [p for p in eal.find_package_referencers_for_asset(f"{OUT}/{name}", True) if str(p) not in mine]


def delete_materials():
    for name in MATERIALS:
        path = f"{OUT}/{name}"
        if not eal.does_asset_exist(path):
            continue
        others = outside_referencers(name, MATERIALS)
        if others:
            # The delete is a force delete: it would null these references, not refuse.
            raise RuntimeError(f"{path} is referenced by {others}: not deleted (rebuild those too, or keep it)")
        if not eal.delete_asset(path) or eal.does_asset_exist(path):
            raise RuntimeError(f"{path} could not be deleted")


def save(asset):
    if not eal.save_loaded_asset(asset, False):
        raise RuntimeError(f"{asset.get_path_name()} could not be saved")


def sheet_settings(tex):
    """column_import.new_volume()'s settings for the sheet (its run(verify=True) checks only the volume's)."""
    return {"srgb": False, "compression_settings": unreal.TextureCompressionSettings.TC_MASKS,
            "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS} if tex else {}


def volume_settings(tex):
    """column_import.new_volume()'s settings for the volume, reading `tex`."""
    return dict(source2d_texture=tex, source2d_tile_size_x=192, source2d_tile_size_y=192,
                compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False,
                mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                filter=unreal.TextureFilter.TF_BILINEAR, never_stream=True)


def is_current(asset, settings, pin):
    return bool(asset) and eal.get_metadata_tag(asset, TAG) == pin and all(
        asset.get_editor_property(k) == v for k, v in settings.items())


def update_in_place(column, tex, vol, pin):
    """Re-import the sheet into its own asset and re-set the volume on it: the same objects, so whatever reads them still does."""
    task = unreal.AssetImportTask()
    for k, v in dict(filename=str(SOURCE / SHEET_PNG), destination_path=OUT, destination_name=column.SHEET,
                     automated=True, replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    imported = list(task.get_objects())
    if len(imported) != 1 or imported[0] != tex:
        # A new object would leave the volume (and so every material reading it) on the old one.
        raise RuntimeError(f"re-importing {column.SHEET} made {imported}, not the existing asset")
    for k, v in sheet_settings(tex).items():
        tex.set_editor_property(k, v)
    eal.set_metadata_tag(tex, TAG, pin)
    save(tex)
    for k, v in volume_settings(tex).items():
        vol.set_editor_property(k, v)
    eal.set_metadata_tag(vol, TAG, pin)
    save(vol)


def shared_field(column, pin):
    """The sheet and the volume: made if missing, kept if built from the pinned PNG, else updated in place. Never deleted."""
    tex_path, vol_path = (f"{OUT}/{n}" for n in SHARED)
    have = [eal.does_asset_exist(p) for p in (tex_path, vol_path)]
    if not any(have):
        vol = column.new_volume(SOURCE / SHEET_PNG)
        tex = eal.load_asset(tex_path)
        for asset in (tex, vol):
            eal.set_metadata_tag(asset, TAG, pin)
            save(asset)
        return vol, "made"
    if not all(have):
        # One without the other: whatever reads the one that exists must keep it, and new_volume() makes both.
        raise RuntimeError(f"{tex_path} exists: {have[0]}, {vol_path} exists: {have[1]}: restore the missing one by hand")
    tex, vol = eal.load_asset(tex_path), eal.load_asset(vol_path)
    if is_current(tex, sheet_settings(tex), pin) and is_current(vol, volume_settings(tex), pin):
        return vol, "kept"
    update_in_place(column, tex, vol, pin)
    return vol, "updated in place"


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


def readers(column, pin):
    """Every package that references the volume loads and reads it (no material left on a null texture); the tags are the pin."""
    vol = eal.load_asset(f"{OUT}/{column.FIELD}")
    tex = eal.load_asset(f"{OUT}/{column.SHEET}")
    if eal.get_metadata_tag(vol, TAG) != pin or eal.get_metadata_tag(tex, TAG) != pin:
        raise RuntimeError(f"{column.SHEET} / {column.FIELD} are not tagged with the pinned PNG's sha256")
    # The registry's referencers are the packages on disk at start-up (in the commandlet it does not record the references of
    # materials made in this session), so this run's own materials are added by name.
    packages = {str(p) for p in eal.find_package_referencers_for_asset(f"{OUT}/{column.FIELD}", True)}
    packages |= {f"{OUT}/{name}" for name in MATERIALS}
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    found = []
    for package in sorted(packages):
        assets = [d.get_asset() for d in registry.get_assets_by_package_name(package)]
        materials = [a for a in assets if isinstance(a, unreal.MaterialInterface)]
        if not materials:
            raise RuntimeError(f"{package} references {column.FIELD} but holds no material")
        for material in materials:
            if vol not in column.MEL.get_material_used_textures(material):
                raise RuntimeError(f"{material.get_path_name()} references {column.FIELD} but does not read it")
            found.append(material.get_name())
    return found


def main():
    pins = check()
    log(f"{SOURCE}: {', '.join(SOURCES)} match column_release.json")
    column, plume = builders()
    pin = pins[SHEET_PNG]
    before = {n: file_sha(n) for n in SHARED}
    if CHECK_ONLY:
        state = "checked only"
    else:
        field, state = shared_field(column, pin)  # first: a refusal here leaves the materials as they were
        delete_materials()
        column.make(field)  # M_RoofSmoke
        # plume_import.run's composition: the same ray setup and shading, plume.py's fixed-lattice march.
        column.make(field, PLUME, column.RAY + plume.MARCH + column.SHADE + plume.STOP + column.RESULT)
    column.run(SOURCE, True)  # Codex's verify pass: controls, settings and the volume read by M_RoofSmoke
    confirm(column)
    found = readers(column, pin)
    for name in SHARED:
        log(f"{OUT}/{name} {state}: package sha256 {before[name]} -> {file_sha(name)}")
    log(f"{OUT}/{column.FIELD} read by {len(found)} material(s), all resolved: {', '.join(found)}")
    log(f"{len(MATERIALS)} materials {'checked' if CHECK_ONLY else 'rebuilt and checked'} under {OUT}")
    log("done")


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # the commandlet carries on after a Python error: say so in the log the runner greps
        unreal.log_error(f"CONTENTION roof column: FAILED: {e}")
        raise
