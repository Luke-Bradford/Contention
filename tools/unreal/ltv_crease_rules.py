"""Pure rules of the #1164 folded-door install (setup_ltv_crease.py): folders, asset paths per bent mesh, and the release check.
No engine: tested by test_crease_binding.py.
"""
import re

OUT = "/Game/Units/Vehicles/Crease"         # the dedicated vehicle material folder CREASE.md asks for
CODEX_ROOT = "/Game/Bench/Court/Crease"     # crease_import.ROOT as delivered: checked, then pointed at OUT while it runs
DRIVE_DOORS = "/Game/Units/Vehicles/Doors"  # setup_ltv_doors.DRIVE (ContentionLtvDoors::DrivingPanelPath)
WRECK_DOORS = "/Game/Units/Vehicles/Combat/Wreck13/Doors"  # wreck_import.PANELS under setup_ltv_doors.FOLDER
WRECK_CHAR = "/Game/Units/Vehicles/Combat/Wreck13/M_Wreck13Char"  # the wreck panels' stock material (wreck_import.install)
BINDINGS = 32                               # 2 factions x 4 doors x (driving + three wreck bodies)
FACTIONS = ("adc", "edp")
_MESH = re.compile(r"SM_(adc|edp)_ltv_(?:(?:burnt|disabled|turret_off)_)?(?:neg|pos)_(?:front|rear)_bent")


def _checked(name):
    if not _MESH.fullmatch(name):
        raise ValueError(f"not a bent LTV door mesh name: {name!r}")
    return name


def mesh_path(name, side):
    """CREASE.md step 3: Combat/Wreck13/Doors under /Game/Units/Vehicles if side == 'char', otherwise Doors."""
    _checked(name)
    wreck = "_ltv_burnt_" in name or "_ltv_disabled_" in name or "_ltv_turret_off_" in name
    if wreck != (side == "char"):
        raise ValueError(f"{name}: side {side!r} does not match a {'wreck' if wreck else 'driving'} door")
    return f"{WRECK_DOORS if side == 'char' else DRIVE_DOORS}/{name}"


def instance_path(name):
    """CREASE.md step 3: ROOT + '/MI_' + name[3:]."""
    return f"{OUT}/MI_{_checked(name)[3:]}"


def stock_path(name, side):
    """The material a freshly imported bent mesh wears on slot 0: the faction's run-13 paint (setup_ltv_doors.import_driving) or
    the Wreck13 char (wreck_import.install)."""
    mesh_path(name, side)
    return WRECK_CHAR if side == "char" else f"/Game/Units/Vehicles/Run13/M_Vehicle_{name.split('_')[1]}"


def parent_path(side):
    """crease_import builds one parent per side: M_Fold_<adc|edp|char>."""
    if side not in FACTIONS + ("char",):
        raise ValueError(side)
    return f"{OUT}/M_Fold_{side}"


def release_files(release, plates_pin, patterns):
    """crease_release.json's pins for the pack's own files (crease.json and the eight sheets), refusing a release whose plates pin
    or file list is not the one crease.py names; its Install/ entries are Codex's Bench copy, not installed here."""
    if release.get("plates") != plates_pin:
        raise ValueError(f"release plates pin {release.get('plates')} is not crease.PIN {plates_pin}")
    loose = {k: v for k, v in release.get("sha256", {}).items() if "/" not in k}
    want = {"crease.json"} | {f"T_Fold_{p}.png" for p in patterns}
    if set(loose) != want:
        raise ValueError(f"release lists {sorted(loose)}, expected {sorted(want)}")
    if not all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in loose.values()):
        raise ValueError("release pins are not sha256 hex")
    return loose
