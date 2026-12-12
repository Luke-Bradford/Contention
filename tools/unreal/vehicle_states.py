"""The army vehicle models of Codex run 13 (D:/Contention/work/assets-r13-army, #628) as the battle view uses them: plain Python,
no Blender and no Unreal, so vehicle_split.py (Blender), setup_vehicles_r13.py (Unreal) and the tests share one rule.

The hand-over has, per unit (data/units.csv id), three states of one GLB node tree each (root > hull > turret_pivot >
turret_pose > turret, weapon; tracks, wheels, debris and residue under root), three LODs per state. The battle view draws a
hull and an optional turret that yaws on the hull's "Turret" socket (ContentionUnitArt.h), so every GLB is split in two:

  hull    every node except turret and weapon: hull, running gear, debris, ground residue; origin = the unit's origin
  turret  turret + weapon; origin on the turret ring (the manifest's turret_ring_m), so it turns in place

and the three states become three pairs of static meshes under /Game/Units/Vehicles (ContentionUnitArt::VehiclePartPath):

  state        manifest key  hull asset              turret asset            drawn while
  intact       intact        SM_<unit>_Hull          SM_<unit>_Turret        the sim's vehicle is sound
  immobilised  damaged       SM_<unit>_Hull_Damaged  SM_<unit>_Turret_Damaged  soldierImmobilised() (vehicles.md 8; the sim's key
                                                                           for it is `damaged`, the hand-over's label "immobilised")
  wreck        knocked_out   SM_<unit>_Hull_Wreck    none: its turret is thrown off, already in the hull mesh
                                                                           the vehicle is dead
"""
import re

UNIT_ID = re.compile(r"[a-z][a-z0-9_]{0,31}")
TURRET_NODES = ("turret", "weapon")   # the nodes that make the turret; everything else with a mesh is the hull
STATES = ("intact", "damaged", "knocked_out")   # the manifest's keys, in the order the game falls through them
LODS = ("0", "1", "2")
# Separate turret mesh: only the states whose turret still sits on the ring and turns. A wreck's turret lies where it was
# thrown (turret_pose), so it stays in the hull mesh.
TURRET_STATES = ("intact", "damaged")
HULL_SUFFIX = {"intact": "", "damaged": "_Damaged", "knocked_out": "_Wreck"}
MATERIAL_SUFFIX = {"vehicle": "_vehicle", "residue": "_ground_residue"}   # the GLB's material names after the family
FILE_PART = re.compile(r"(hull|turret)")
# Parts that move on the model (#634). Wheels, roadwheels, idlers and sprockets turn about their axle by the distance driven,
# the weapon pitches about its trunnion by the gun pitch; both are done by world position offset in the material from two
# per-vertex values (MOTION_UV_*), so the hull and the turret stay one mesh each. The track belts stay still: the hand-over
# models every shoe as geometry baked into the atlas, so a belt cannot scroll.
WHEEL_NODE = re.compile(r"(wheel|roadwheel|idler|drive)_[a-z0-9]+")
GUN_NODES = ("weapon",)
SPIN_NONE, SPIN_GUN = 0.0, -1.0   # the Anim channel's first value: > 0 is a wheel's radius in metres


def check_unit(unit_id):
    """The id, or ValueError. It becomes an asset name and a file name."""
    if not isinstance(unit_id, str) or not UNIT_ID.fullmatch(unit_id):
        raise ValueError(f"vehicle unit id {unit_id!r}: expected lower-case letters, digits and _")
    return unit_id


def asset_name(unit_id, part, state):
    """SM_<unit>_Hull / _Turret with the state's suffix (HULL_SUFFIX); None where the state has no such part."""
    check_unit(unit_id)
    if not FILE_PART.fullmatch(part):
        raise ValueError(f"part {part!r}: expected hull or turret")
    if state not in HULL_SUFFIX:
        raise ValueError(f"state {state!r}: expected one of {', '.join(STATES)}")
    if part == "turret" and state not in TURRET_STATES:
        return None
    return f"SM_{unit_id}_{part.capitalize()}{HULL_SUFFIX[state]}"


def file_name(unit_id, state, part, lod):
    """The FBX vehicle_split.py writes for one part of one LOD of one state."""
    check_unit(unit_id)
    if lod not in LODS or state not in HULL_SUFFIX or not FILE_PART.fullmatch(part):
        raise ValueError(f"file_name({unit_id!r}, {state!r}, {part!r}, {lod!r})")
    return f"{unit_id}_{state}_{part}_lod{lod}.fbx"


def motion_kind(name):
    """'wheel', 'gun' or None for a GLB object name (Blender may add .001): which motion the material gives its vertices."""
    base = name.split(".")[0]
    if WHEEL_NODE.fullmatch(base):
        return "wheel"
    if base in GUN_NODES:
        return "gun"
    return None


def split_names(names):
    """(hull, turret): a GLB's object names (Blender may add .001) split by TURRET_NODES; the debris and residue
    empties (no mesh) are the caller's to leave out."""
    hull, turret = [], []
    for name in names:
        (turret if name.split(".")[0] in TURRET_NODES else hull).append(name)
    return hull, turret


def ring_unreal_cm(ring_m):
    """The turret ring in Blender / manifest metres (x forward, y left, z up) as an Unreal socket offset in cm (y right)."""
    x, y, z = ring_m
    return (x * 100.0, -y * 100.0, z * 100.0)


def material_kind(family, slot_name):
    """'vehicle' or 'residue' for a material slot named <family>_vehicle / <family>_ground_residue (Blender and the importer
    may add .001 / _001 / a number); None for any other name."""
    base = re.sub(r"(\.\d+|_\d+)$", "", slot_name)
    for kind, suffix in MATERIAL_SUFFIX.items():
        if base == family + suffix:
            return kind
    return None


def texture_set(state, faction):
    """Which atlas a state wears: the wreck atlas for knocked_out, else the faction's."""
    if state == "knocked_out":
        return "wreck"
    if faction not in ("adc", "edp"):
        raise ValueError(f"faction {faction!r}")
    return faction


def jobs(manifest):
    """Every GLB to split: a list of dicts (unit, family, faction, state, lod, source, ring_m, turret) in manifest order,
    ValueError for a unit or state the game cannot draw. manifest: the parsed manifest.json."""
    out = []
    assets = manifest.get("assets")
    if not isinstance(assets, dict) or not assets:
        raise ValueError("manifest: assets must be an object of unit id -> record")
    for unit_id, rec in assets.items():
        check_unit(unit_id)
        ring = rec.get("turret_ring_m")
        if not (isinstance(ring, list) and len(ring) == 3 and all(isinstance(v, (int, float)) for v in ring)):
            raise ValueError(f"{unit_id}: turret_ring_m must be three numbers")
        for state in STATES:
            lods = rec.get("states", {}).get(state, {}).get("lods")
            if not isinstance(lods, dict) or sorted(lods) != sorted(LODS):
                raise ValueError(f"{unit_id}: state {state} needs lods {', '.join(LODS)}")
            for lod in LODS:
                out.append({"unit": unit_id, "family": rec["family"], "faction": rec["faction"], "state": state,
                            "lod": lod, "source": lods[lod]["file"], "ring_m": ring,
                            "turret": state in TURRET_STATES})
    return out
