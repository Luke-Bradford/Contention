"""Pure rules of the run-20 building import (#683): no `unreal` import, so tests run anywhere.

setup_buildings_r20.py imports map 01's 11 buildings with these. The GLBs reference their shared textures by relative
URI; ruin_kit.strip_glb() removes those references so the importer makes only a mesh and a named material slot per
primitive, and the slots then get the master material's instances (one per shared texture set and building).
"""
import json
import math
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


# #708: the drawn windows of a model, for the game to stand garrisoned men at (ContentionGarrisonWindows). Every pane of the run's
# glass (the primitives of the OpaqueGlazing material: one flat quad per window, entry windows too) becomes a socket on the mesh.
GLAZING = "OpaqueGlazing"
WINDOW_SOCKET = "Window_"        # ContentionGarrisonWindows::SocketPrefix; Window_00, Window_01, ...
MAX_WINDOWS = 100                # two digits; a run-20 building has 7 to 30
_COMPONENTS = {5126: ("f", 4), 5125: ("I", 4), 5123: ("H", 2), 5121: ("B", 1)}
_WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}


def _glb_parts(data):
    """(JSON document, binary chunk) of a GLB."""
    length, _kind = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20:20 + length])
    at = 20 + length
    if at + 8 > len(data):
        return doc, b""
    blen, _bkind = struct.unpack_from("<II", data, at)
    return doc, data[at + 8:at + 8 + blen]


def _read_accessor(doc, binary, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    fmt, size = _COMPONENTS[acc["componentType"]]
    n = _WIDTHS[acc["type"]]
    stride = view.get("byteStride", size * n)
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    return [struct.unpack_from("<" + fmt * n, binary, start + i * stride) for i in range(acc["count"])]


def glazing_panes(data):
    """The window panes of a run-20 GLB: [{"centre": (x, y, z), "out": (x, z), "width": w, "height": h}] in glTF axes (x east, y up,
    z south), metres. A pane is one connected piece of the OpaqueGlazing primitives (triangles sharing a corner, to the millimetre);
    `out` is its horizontal unit normal (the side the glass faces), `width` its extent along the wall and `height` its extent up.
    A piece that faces up or down more than sideways (a roof light) is left out. Sorted by facing, height, then position, so the
    socket names are the same on every import. The file's node must carry no transform of its own (raises ValueError)."""
    doc, binary = _glb_parts(data)
    for node in doc.get("nodes", []):
        if any(k in node for k in ("matrix", "translation", "rotation", "scale")):
            raise ValueError(f"node {node.get('name')!r} has a transform: panes would be read in the wrong place")
    names = [m.get("name") for m in doc.get("materials", [])]
    panes = []
    for mesh in doc.get("meshes", []):
        for prim in mesh["primitives"]:
            if prim.get("material") is None or names[prim["material"]] != GLAZING:
                continue
            pos = _read_accessor(doc, binary, prim["attributes"]["POSITION"])
            nrm = _read_accessor(doc, binary, prim["attributes"]["NORMAL"])
            idx = [i[0] for i in _read_accessor(doc, binary, prim["indices"])] if "indices" in prim else list(range(len(pos)))
            parent = list(range(len(pos)))

            def root(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]
                    i = parent[i]
                return i

            first = {}
            for i, p in enumerate(pos):
                key = tuple(round(c, 3) for c in p)
                if key in first:
                    parent[root(i)] = root(first[key])
                else:
                    first[key] = i
            for t in range(0, len(idx) - 2, 3):
                a, b, c = idx[t:t + 3]
                parent[root(b)] = root(a)
                parent[root(c)] = root(a)
            groups = {}
            for i in sorted(set(idx)):
                groups.setdefault(root(i), []).append(i)
            for members in groups.values():
                nx = sum(nrm[i][0] for i in members)
                ny = sum(nrm[i][1] for i in members)
                nz = sum(nrm[i][2] for i in members)
                flat = (nx * nx + nz * nz) ** 0.5
                if flat <= abs(ny) or flat == 0.0:
                    continue
                ox, oz = nx / flat, nz / flat
                lo = [min(pos[i][k] for i in members) for k in range(3)]
                hi = [max(pos[i][k] for i in members) for k in range(3)]
                along = [pos[i][0] * -oz + pos[i][2] * ox for i in members]
                panes.append({"centre": tuple((lo[k] + hi[k]) / 2.0 for k in range(3)), "out": (ox, oz),
                              "width": max(along) - min(along), "height": hi[1] - lo[1]})
    panes.sort(key=lambda p: (round(p["out"][0], 2), round(p["out"][1], 2), round(p["centre"][1], 2),
                              round(p["centre"][0], 2), round(p["centre"][2], 2)))
    if len(panes) > MAX_WINDOWS:
        raise ValueError(f"{len(panes)} panes: more than {MAX_WINDOWS} window sockets")
    return panes


def window_sockets(panes):
    """[(name, location cm, yaw degrees, scale)] of the panes as Unreal mesh sockets. The run's files import with glTF x as Unreal X,
    glTF z (south) as Y and glTF y (up) as Z (ContentionBuildingModel::MeshToSimLocal; setup_building_windows.py checks the mesh's
    bounds against it). The yaw points the socket's X axis out of the glass; the scale carries the pane's size in metres (X width,
    Z height; Y 1), read back by ContentionGarrisonWindows::PaneFromSocket."""
    out = []
    for i, p in enumerate(panes):
        x, y, z = p["centre"]
        ox, oz = p["out"]
        yaw = math.degrees(math.atan2(oz, ox))
        out.append((f"{WINDOW_SOCKET}{i:02d}", (x * 100.0, z * 100.0, y * 100.0), yaw, (p["width"], 1.0, p["height"])))
    return out


def gltf_bounds_cm(lo, hi):
    """glb_bounds' (min, max) in glTF axes as the Unreal mesh's (min, max) centimetres, by window_sockets' axis mapping."""
    return (lo[0] * 100.0, lo[2] * 100.0, lo[1] * 100.0), (hi[0] * 100.0, hi[2] * 100.0, hi[1] * 100.0)
