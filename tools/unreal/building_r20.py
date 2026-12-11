"""Pure rules of the run-20 building import (#683): no `unreal` import, so tests run anywhere.

setup_buildings_r20.py imports map 01's 11 buildings with these. The GLBs reference their shared textures by relative
URI; ruin_kit.strip_glb() removes those references so the importer makes only a mesh and a named material slot per
primitive, and the slots then get the master material's instances (one per shared texture set and building).
"""
import json
import struct

import ruin_kit

# The eight shared texture sets of the run (manifest shared_texture_sets), and the multiplier the master material
# applies where an ageing mask's blue channel (repairs) is set: UNREAL.md, "Master material", step 3. 1.0 = no change.
SETS = ("LimeRender", "ClayTile", "FiredBrick", "TimberBoard", "ProfileSheet", "CastMineral", "PaintedJoinery",
        "OpaqueGlazing")
REPAIR_TINT = {
    "ClayTile": (1.56, 1.33, 1.13),
    "ProfileSheet": (1.35, 1.48, 1.50),
    "LimeRender": (1.38, 1.33, 1.19),
    "TimberBoard": (1.38, 1.33, 1.19),
    "FiredBrick": (1.38, 1.33, 1.19),
    "CastMineral": (1.0, 1.0, 1.0),
    "PaintedJoinery": (1.0, 1.0, 1.0),
    "OpaqueGlazing": (1.0, 1.0, 1.0),
}
# #692: the repeat (metres) of the tiling roof weathering texture (building_weather.py makes it; the master samples it in world XY).
WEATHER_REPEAT_M = 8.0
LODS = ("lod0", "lod1", "lod2")
EXPECTED_BUILDINGS = 11
SIZE_TOLERANCE_M = 0.05


def check_manifest(manifest):
    """Problems with the run-20 manifest (an empty list is fine)."""
    problems = []
    seen = set()
    for key in SETS:
        if key not in manifest.get("shared_texture_sets", {}):
            problems.append(f"shared set {key} missing")
    buildings = manifest.get("buildings", [])
    if len(buildings) != EXPECTED_BUILDINGS:
        problems.append(f"{len(buildings)} buildings, expected {EXPECTED_BUILDINGS}")
    for b in buildings:
        bid = b.get("id")
        if not ruin_kit.valid_id(bid):
            problems.append(f"bad building id {bid!r}")
            continue
        if bid in seen:
            problems.append(f"building {bid} listed twice")
        seen.add(bid)
        for lod in LODS:
            rel = b.get("lods", {}).get(lod, {}).get("glb")
            if not rel or not ruin_kit.safe_relative(rel):
                problems.append(f"{bid}: {lod} file {rel!r} missing or leaves the folder")
        slots = b.get("lods", {}).get("lod0", {}).get("material_slots", [])
        for slot in slots:
            if slot not in SETS:
                problems.append(f"{bid}: material slot {slot!r} is not a shared set")
        ageing = b.get("ageing_mask", {}).get("file")
        if not ageing or not ruin_kit.safe_relative(ageing):
            problems.append(f"{bid}: ageing mask {ageing!r} missing or leaves the folder")
        if len(b.get("centroid_map_m", [])) != 2 or len(b.get("footprint_map_m", [])) < 3:
            problems.append(f"{bid}: centroid or footprint missing")
    return problems


def glb_bounds(data):
    """(min, max) of every POSITION accessor of a GLB in glTF axes (x east, y up, z south), metres."""
    length, _kind = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20:20 + length])
    lo, hi = [1e30] * 3, [-1e30] * 3
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            acc = doc["accessors"][prim["attributes"]["POSITION"]]
            for i in range(3):
                lo[i] = min(lo[i], acc["min"][i])
                hi[i] = max(hi[i], acc["max"][i])
    return lo, hi


def sorted_extents(lo, hi):
    """Axis lengths, smallest first: the importer may turn the file's axes, so sizes are compared sorted."""
    return sorted(h - l for l, h in zip(lo, hi))


def area_centroid(polygon):
    """Area centroid of a simple polygon [(x, y), ...] (the manifest's pivot rule)."""
    area = cx = cy = 0.0
    n = len(polygon)
    for i in range(n):
        x0, y0 = polygon[i]
        x1, y1 = polygon[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    area *= 0.5
    return cx / (6.0 * area), cy / (6.0 * area)
