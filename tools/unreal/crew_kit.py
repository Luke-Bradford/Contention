"""Rules for the crew-weapon kit (#1031): plain Python, no editor, tested by test_crew_kit.py.

Codex's delivery (tools/art/court/CREW_KIT.md, read-only to this lane) has two manifests:
  Props/manifest.json   per faction, weapon family and state (carried / deployed) three GLB LODs with one Kit slot, the
                        attach points (attach_m) and bounds (bounds_m) in Blender metres: X forward, Y left, Z up
  Backs/empty.json      per faction the AT soldier (variant 3) without the launcher on his back, three FBX LODs
setup_crew_kit.py imports them; the battle view (ContentionCrewKit.h) loads them by the names made here.
"""
import hashlib
import re

FAMILIES = ("gpmg", "atgm_command", "atgm_light")
STATES = ("carried", "deployed")
LODS = (0, 1, 2)
SOCKETS = ("muzzle", "grip", "stock")   # attach_m keys the game reads, as sockets Muzzle, Grip, Stock
SOCKET_NAMES = tuple(key.capitalize() for key in SOCKETS)
EMPTY_BACK_VARIANT = 3                  # ContentionUnitArt::ESoldierRole::AntiArmour
ID = re.compile(r"^[a-z][a-z0-9_]*$")
BOUNDS_TOLERANCE_CM = 1.0


def asset_name(faction, family, state):
    """The static mesh name: ContentionCrewKit::PropPath builds the same one."""
    return f"SM_Crew_{faction}_{family}_{state}"


def empty_back_name(faction):
    """The AT soldier without the launcher on his back: ContentionCrewKit::EmptyBackPath builds the same one."""
    return f"SK_SoldierEmpty_{faction}_{EMPTY_BACK_VARIANT}"


def to_unreal_cm(point_m):
    """Blender metres (X forward, Y left, Z up) to Unreal centimetres (X forward, Y right, Z up)."""
    x, y, z = point_m
    return (100.0 * x, -100.0 * y, 100.0 * z)


def bounds_cm(bounds_m):
    """[[min], [max]] in Blender metres to (min, max) in Unreal cm: the Y flip swaps which end is the minimum."""
    (x0, y0, z0), (x1, y1, z1) = bounds_m
    return (100.0 * x0, -100.0 * y1, 100.0 * z0), (100.0 * x1, -100.0 * y0, 100.0 * z1)


def gltf_to_blender(point):
    """A GLB position (stored X, Z, -Y) back in Blender axes."""
    gx, gy, gz = point
    return (gx, -gz, gy)


def gltf_bounds_m(lo, hi):
    """(min, max) of a GLB's POSITION accessors in Blender axes (metres)."""
    a, b = gltf_to_blender(lo), gltf_to_blender(hi)
    return tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b))


def bounds_problems(name, want, got, tolerance=BOUNDS_TOLERANCE_CM):
    """[] when the box `got` is within tolerance of `want` (both (min, max) in cm, axes not sorted: a turned or mirrored
    import is caught too)."""
    problems = []
    for end, w, g in (("min", want[0], got[0]), ("max", want[1], got[1])):
        if any(abs(a - b) > tolerance for a, b in zip(w, g)):
            problems.append(f"{name}: imported {end} {tuple(round(v, 1) for v in g)} cm, the manifest says "
                            f"{tuple(round(v, 1) for v in w)}")
    return problems


def sockets_cm(lod):
    """[(socket name, (x, y, z) cm)] from a LOD record's attach_m, in SOCKETS order; absent points are skipped."""
    attach = lod.get("attach_m", {})
    return [(key.capitalize(), to_unreal_cm(attach[key])) for key in SOCKETS if key in attach]


def check_props(manifest):
    """Problems with Props/manifest.json (an empty list is fine)."""
    problems, seen = [], set()
    for model in manifest.get("models", []):
        faction, family, state = model.get("faction"), model.get("family"), model.get("state")
        tag = f"{faction}/{family}/{state}"
        if not isinstance(faction, str) or not ID.match(faction):
            problems.append(f"{tag}: bad faction id")
            continue
        if family not in FAMILIES:
            problems.append(f"{tag}: unknown family")
        if state not in STATES:
            problems.append(f"{tag}: unknown state")
        if (faction, family, state) in seen:
            problems.append(f"{tag}: listed twice")
        seen.add((faction, family, state))
        lods = model.get("lods", [])
        if [l.get("level") for l in lods] != list(LODS):
            problems.append(f"{tag}: LODs are not {list(LODS)} in order")
            continue
        for lod in lods:
            if not str(lod.get("file", "")).endswith(".glb") or "/" in lod["file"] or "\\" in lod["file"]:
                problems.append(f"{tag}: LOD {lod['level']} file {lod.get('file')!r} is not a bare .glb name")
            if not re.fullmatch(r"[0-9a-f]{64}", str(lod.get("sha256", ""))):
                problems.append(f"{tag}: LOD {lod['level']} has no sha256")
            if len(lod.get("bounds_m", [])) != 2:
                problems.append(f"{tag}: LOD {lod['level']} has no bounds")
        if "muzzle" not in lods[0].get("attach_m", {}):
            problems.append(f"{tag}: no muzzle point")
    return problems


def check_backs(records):
    """Problems with Backs/empty.json (an empty list is fine): per faction LODs 0, 1, 2, each an FBX with a sha256."""
    problems, by_faction = [], {}
    for rec in records:
        faction = rec.get("faction")
        if not isinstance(faction, str) or not ID.match(faction):
            problems.append(f"bad faction id {faction!r}")
            continue
        by_faction.setdefault(faction, []).append(rec)
        if not str(rec.get("file", "")).endswith(".fbx") or "/" in rec["file"] or "\\" in rec["file"]:
            problems.append(f"{faction}: file {rec.get('file')!r} is not a bare .fbx name")
        if not re.fullmatch(r"[0-9a-f]{64}", str(rec.get("sha256", ""))):
            problems.append(f"{faction}: LOD {rec.get('level')} has no sha256")
    for faction, recs in by_faction.items():
        if sorted(r.get("level") for r in recs) != list(LODS):
            problems.append(f"{faction}: LODs are not {list(LODS)}")
    return problems


def backs_by_faction(records):
    """{faction: [file of LOD 0, 1, 2]}; check_backs first."""
    out = {}
    for rec in sorted(records, key=lambda r: (r["faction"], r["level"])):
        out.setdefault(rec["faction"], []).append(rec["file"])
    return out


def sha256(data):
    return hashlib.sha256(data).hexdigest()
