"""Pure rules of the #1174 install (setup_ltv_marks.py): folders, asset names, the release checks and the door LOD sizes.
No engine: tested by test_marks_binding.py.
"""
import math
import re

CLOSED = "/Game/Units/Vehicles/Closed"      # ContentionLtvDoors::ClosedHullPath
PLATE = "/Game/Units/Vehicles/Plate13"      # ContentionLtvPaint::PlateMaterialPath
DENT = "/Game/Units/Vehicles/Dent"          # ContentionLtvPaint::DentInstancePath
VEHICLES = "/Game/Units/Vehicles"
DRIVE_DOORS = "/Game/Units/Vehicles/Doors"  # setup_ltv_doors.DRIVE
# CLOSED_HULLS.md 1: "Its hulls.json SHA-256 is 5e36...e2a4".
HULLS_SHA256 = "5e36d1c80d4637a60485f3f5fbe5a1a55c39c09912310d39025eca7ce5e5e2a4"
UNITS = ("adc_ltv", "edp_ltv")
POSES = ("intact", "damaged")               # ContentionLtvDoors::EPose order
KEYS = ("neg_front", "neg_rear", "pos_front", "pos_rear")
SHAPES = ("whole", "broken", "bent")
SIDES = ("adc", "edp", "char")              # Plate13 parents: the two factions' driving paint and the wreck char
LOD_SCREEN_SIZES = (1.0, 0.3, 0.12)         # the run-13 hulls and the carriers (CLOSED_HULLS.md 3)
DENT_ASSETS = 32 + 3 + 8                    # instances, M_Scored parents, fold sheets (crease_import.run with scored_root)
_HEX = re.compile(r"[0-9a-f]{64}")


def closed_name(unit, pose):
    if unit not in UNITS or pose not in POSES:
        raise ValueError((unit, pose))
    return f"SM_{unit}_closed_{pose}"


def closed_fbx(unit, pose, lod):
    if lod not in (0, 1, 2):
        raise ValueError(lod)
    return f"{closed_name(unit, pose)[3:]}_lod{lod}.fbx"


def run13_hull(unit, pose):
    """The run-13 single a closed hull stands in for (ContentionUnitArt::VehiclePartPath Hull / Hull_Damaged), whose Turret socket
    it takes (CLOSED_HULLS.md 2: "copy each original matching Turret socket position")."""
    closed_name(unit, pose)
    return f"{VEHICLES}/SM_{unit}_Hull" + ("" if pose == "intact" else "_Damaged")


def driving_panels(unit):
    """The 12 separate driving door meshes of a unit (24 across both), whose LODs are scaled (CLOSED_HULLS.md 3)."""
    if unit not in UNITS:
        raise ValueError(unit)
    return [f"{DRIVE_DOORS}/SM_{unit}_{key}_{shape}" for key in KEYS for shape in SHAPES]


def damaged_carrier(unit):
    """CLOSED_HULLS.md 3: "The reference is that unit's damaged carrier"."""
    if unit not in UNITS:
        raise ValueError(unit)
    return f"{DRIVE_DOORS}/SM_{unit}_damaged_carrier"


def closed_files(release, hulls, doors_pin):
    """{fbx name: record} for the twelve hull FBXs, after checking hulls.json (already checked against HULLS_SHA256) is the
    release CLOSED_HULLS.md names: the same document as closed_release.json, pinned to the split kit's doors.json, exactly the
    twelve files, each with a sha256 and a positive triangle count."""
    if release != hulls:
        raise ValueError("hulls.json is not closed_release.json")
    if hulls.get("doors") != doors_pin:
        raise ValueError(f"hulls.json pins doors.json {hulls.get('doors')}, not the installed kit's {doors_pin}")
    files = hulls.get("files")
    want = {closed_fbx(u, p, lod) for u in UNITS for p in POSES for lod in range(3)}
    if not isinstance(files, dict) or set(files) != want:
        raise ValueError(f"hulls.json lists {sorted(files) if isinstance(files, dict) else files!r}")
    for name, rec in files.items():
        if not (isinstance(rec, dict) and isinstance(rec.get("sha256"), str) and _HEX.fullmatch(rec["sha256"])
                and isinstance(rec.get("triangles"), int) and not isinstance(rec["triangles"], bool) and rec["triangles"] > 0):
            raise ValueError(f"{name}: no sha256 or triangle count")
    return files


def dent_release(release, plates_pin, crease_pin):
    """DENTS.md "Verify these hashes": the release pins the same plates.json and crease pack the build reads (Codex's own
    crease.PIN and crease.MASK_PIN) and lists his 43 Bench packages. Those packages are his private stage's; this install builds
    its own from the same inputs, so only the pins are taken."""
    if release.get("plates") != plates_pin or release.get("crease") != crease_pin:
        raise ValueError(f"dent_release.json pins plates {release.get('plates')} / crease {release.get('crease')}, not "
                         f"{plates_pin} / {crease_pin}")
    packages = release.get("sha256")
    if not isinstance(packages, dict) or len(packages) != DENT_ASSETS:
        raise ValueError(f"dent_release.json lists {len(packages) if isinstance(packages, dict) else packages!r} packages")
    return packages


def door_lod_sizes(panel_radius, carrier_radius):
    """Codex's door_lods.screen_sizes, restated so it can be tested without his folder on the path: [1, .3 r, .12 r] with r the
    panel's bounding-sphere radius over the damaged carrier's."""
    if not (math.isfinite(panel_radius) and math.isfinite(carrier_radius) and 0.0 < panel_radius < carrier_radius):
        raise ValueError("Expected the panel radius below the carrier radius")
    ratio = panel_radius / carrier_radius
    return [1.0, 0.3 * ratio, 0.12 * ratio]


def dent_instance(mesh_name):
    """DENTS.md: "MI_ plus the mesh name without SM_" in the Dent folder."""
    if not re.fullmatch(r"SM_(adc|edp)_ltv_(?:(?:burnt|disabled|turret_off)_)?(?:neg|pos)_(?:front|rear)_bent", mesh_name):
        raise ValueError(mesh_name)
    return f"{DENT}/MI_{mesh_name[3:]}"
