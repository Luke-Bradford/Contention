"""Section-depth kit pieces and pane ids for the two proof buildings (#705), added to a run-20 GLB before import.

Pure Python (no engine, no numpy): read a GLB, append boxes as new primitives, set a per-pane id in the glazing's
vertex colour, write the GLB back. setup_material_705.py calls `kit_glb` on the stripped copy of village_house_2 and
village_church; the output is a new file, the run-20 originals are never touched.

Coordinates: the GLB is right-handed Y-up, (east, up, -north) relative to the footprint's area centroid (UNREAL.md of run 20).

What is added (the measured state is in the PR: reveals are already 29 cm deep and sills project 12 cm, so those stay):
  plinth   a cast-mineral band, 0.40 m above grade and 0.15 m below it (so it meets sloping ground), 4 cm proud of the wall,
           along every footprint edge except across door openings
  lintel   a 17 cm cast-mineral head over each window opening, 4 cm proud, 28 cm wider than the pane
Glazing: COLOR_0.r of every pane becomes a stable id in 0..1 (a hash of the pane's position in the object's own frame, which
does not move when the building is placed); the glass material reads it.
"""
import json
import math
import struct

GLB_MAGIC = 0x46546C67
JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942

PLINTH_TOP_M, PLINTH_BELOW_M, PLINTH_PROUD_M, PLINTH_INSET_M = 0.40, 0.15, 0.04, 0.06
DOOR_GAP_MARGIN_M = 0.06
LINTEL_H_M, LINTEL_PROUD_M, LINTEL_INSET_M, LINTEL_OVERHANG_M = 0.17, 0.04, 0.06, 0.14
MAX_WINDOW_HEIGHT_M = 1.8       # taller panes are door lights: no lintel
CAST_MINERAL_REPEAT_M = 0.73    # run 20's repeat of the CastMineral set: UV0 of a kit piece is metres over this


def read_glb(data):
    magic, version, _total = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC or version != 2:
        raise ValueError("not a glTF 2 binary")
    jlen, kind = struct.unpack_from("<II", data, 12)
    if kind != JSON_CHUNK:
        raise ValueError("first chunk is not JSON")
    doc = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, bkind = struct.unpack_from("<II", data, off)
    if bkind != BIN_CHUNK:
        raise ValueError("second chunk is not BIN")
    return doc, bytearray(data[off + 8:off + 8 + blen])


def write_glb(doc, binary):
    body = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    binary = bytes(binary) + b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(body) + 8 + len(binary)
    return (struct.pack("<III", GLB_MAGIC, 2, total) + struct.pack("<II", len(body), JSON_CHUNK) + body
            + struct.pack("<II", len(binary), BIN_CHUNK) + binary)


_COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
_FORMATS = {5126: "f", 5125: "I", 5123: "H", 5121: "B"}


def read_accessor(doc, binary, index):
    """List of tuples (floats or ints) of an accessor; interleaved views are honoured."""
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    n = _COMPONENTS[acc["type"]]
    fmt = _FORMATS[acc["componentType"]]
    size = struct.calcsize("<" + fmt)
    stride = view.get("byteStride") or n * size
    base = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    return [struct.unpack_from("<" + fmt * n, binary, base + i * stride) for i in range(acc["count"])]


def _write_accessor_values(doc, binary, index, rows):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    n = _COMPONENTS[acc["type"]]
    fmt = _FORMATS[acc["componentType"]]
    size = struct.calcsize("<" + fmt)
    stride = view.get("byteStride") or n * size
    base = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    for i, row in enumerate(rows):
        struct.pack_into("<" + fmt * n, binary, base + i * stride, *row)


def material_index(doc, name):
    for i, m in enumerate(doc["materials"]):
        if m.get("name") == name:
            return i
    raise KeyError(f"material {name} not in the GLB")


def primitive_of(doc, name):
    index = material_index(doc, name)
    for prim in doc["meshes"][0]["primitives"]:
        if prim.get("material") == index:
            return prim
    raise KeyError(f"no primitive uses {name}")


def panes(doc, binary):
    """The glazing's quads as dicts: axis (0 = x, 2 = z) of the pane's normal, its coordinate on that axis, lateral range
    (lo, hi) along the other horizontal axis, and the vertical range. A pane is a connected quad (4 vertices)."""
    prim = primitive_of(doc, "OpaqueGlazing")
    pos = read_accessor(doc, binary, prim["attributes"]["POSITION"])
    out = []
    for i in range(0, len(pos) - 3, 4):
        quad = pos[i:i + 4]
        spans = [max(p[a] for p in quad) - min(p[a] for p in quad) for a in range(3)]
        axis = 0 if spans[0] < 1e-4 else 2 if spans[2] < 1e-4 else None
        if axis is None:
            continue    # not an axis-aligned pane: no kit piece
        lat = 2 - axis
        out.append({"first_vertex": i, "axis": axis, "at": quad[0][axis],
                    "lo": min(p[lat] for p in quad), "hi": max(p[lat] for p in quad),
                    "y0": min(p[1] for p in quad), "y1": max(p[1] for p in quad)})
    return out


def pane_id(pane):
    """A stable id in 0..1 from where the pane is in the object's frame (millimetres; no randomness, no placement)."""
    key = (round(pane["at"] * 1000), round((pane["lo"] + pane["hi"]) * 500), round((pane["y0"] + pane["y1"]) * 500))
    h = 2166136261
    for v in key:
        for byte in struct.pack("<i", v):
            h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return (h % 100003) / 100003.0


def set_pane_ids(doc, binary):
    """Write each pane's id into COLOR_0.r of the glazing primitive (all four vertices of the pane). Returns the ids."""
    prim = primitive_of(doc, "OpaqueGlazing")
    acc = prim["attributes"]["COLOR_0"]
    if doc["accessors"][acc]["componentType"] != 5126:
        raise ValueError("glazing COLOR_0 is not float: the pane id writer expects the run-20 layout")
    colours = [list(c) for c in read_accessor(doc, binary, acc)]
    ids = []
    for p in panes(doc, binary):
        pid = pane_id(p)
        ids.append(pid)
        for k in range(p["first_vertex"], p["first_vertex"] + 4):
            colours[k][0] = pid
    _write_accessor_values(doc, binary, acc, colours)
    return ids


# ---- boxes -----------------------------------------------------------------------------------------------------------

def _append_view(doc, binary, payload, target=None):
    while len(binary) % 4:
        binary.append(0)
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(payload), **({"target": target} if target else {})})
    binary.extend(payload)
    return len(doc["bufferViews"]) - 1


def _append_accessor(doc, binary, rows, comp, typ, target, bounds=False):
    fmt = _FORMATS[comp]
    n = _COMPONENTS[typ]
    payload = b"".join(struct.pack("<" + fmt * n, *r) if n > 1 else struct.pack("<" + fmt, r) for r in rows)
    view = _append_view(doc, binary, payload, target)
    acc = {"bufferView": view, "componentType": comp, "count": len(rows), "type": typ}
    if bounds:
        acc["min"] = [min(r[a] for r in rows) for a in range(n)]
        acc["max"] = [max(r[a] for r in rows) for a in range(n)]
    doc["accessors"].append(acc)
    return len(doc["accessors"]) - 1


def box_mesh(lo, hi):
    """Axis-aligned box (lo, hi corner): positions, normals, uv metres (u, v per face) and indices, flat shaded."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    faces = [  # normal, four corners counter-clockwise seen from outside, (u axis, v axis)
        ((1, 0, 0), [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], (2, 1)),
        ((-1, 0, 0), [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (2, 1)),
        ((0, 1, 0), [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], (0, 2)),
        ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, 2)),
        ((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 1)),
        ((0, 0, -1), [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], (0, 1)),
    ]
    pos, nrm, uv, idx = [], [], [], []
    for normal, corners, (ua, va) in faces:
        base = len(pos)
        for c in corners:
            pos.append(c)
            nrm.append(normal)
            uv.append((c[ua] / CAST_MINERAL_REPEAT_M, c[va] / CAST_MINERAL_REPEAT_M))
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return pos, nrm, uv, idx


def add_boxes(doc, binary, material_name, boxes, nearest_from):
    """Append one primitive holding all `boxes` ((lo, hi) corners) in material `material_name`. UV1 (the ageing atlas) and
    COLOR_0 of each vertex come from the nearest vertex of primitive `nearest_from` (a material name), so a kit piece
    carries the weathering chart and tint of the wall or sill it sits against."""
    if not boxes:
        return 0
    src = primitive_of(doc, nearest_from)
    src_pos = read_accessor(doc, binary, src["attributes"]["POSITION"])
    src_uv1 = read_accessor(doc, binary, src["attributes"]["TEXCOORD_1"])
    src_col = read_accessor(doc, binary, src["attributes"]["COLOR_0"])
    ncol = len(src_col[0])
    pos, nrm, uv0, uv1, col, idx = [], [], [], [], [], []
    for lo, hi in boxes:
        p, n, u, i = box_mesh(lo, hi)
        base = len(pos)
        for v in p:
            j = min(range(len(src_pos)), key=lambda k: (src_pos[k][0] - v[0]) ** 2 + (src_pos[k][1] - v[1]) ** 2 + (src_pos[k][2] - v[2]) ** 2)
            uv1.append(tuple(src_uv1[j]))
            col.append(tuple(src_col[j]))
        pos += p
        nrm += n
        uv0 += u
        idx += [base + k for k in i]
    prim = {"attributes": {
        "POSITION": _append_accessor(doc, binary, pos, 5126, "VEC3", 34962, bounds=True),
        "NORMAL": _append_accessor(doc, binary, nrm, 5126, "VEC3", 34962),
        "TEXCOORD_0": _append_accessor(doc, binary, uv0, 5126, "VEC2", 34962),
        "TEXCOORD_1": _append_accessor(doc, binary, uv1, 5126, "VEC2", 34962),
        "COLOR_0": _append_accessor(doc, binary, col, 5126, "VEC3" if ncol == 3 else "VEC4", 34962),
    }, "indices": _append_accessor(doc, binary, idx, 5125, "SCALAR", 34963), "material": material_index(doc, material_name)}
    doc["meshes"][0]["primitives"].append(prim)
    return len(boxes)


# ---- what to add ---------------------------------------------------------------------------------------------------------

def _signed_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2


def plinth_boxes(footprint, centroid, doors):
    """Plinth boxes in GLB coordinates. `footprint`: outline in map metres (east, north); `centroid`: the pivot (map metres);
    `doors`: [(east, north, width_m)] opening centres in map metres, which leave a gap in the band."""
    if len(footprint) < 3:
        return []
    ccw = _signed_area(footprint) > 0
    out = []
    for i, a in enumerate(footprint):
        b = footprint[(i + 1) % len(footprint)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 0.5 or (abs(dx) > 1e-6 and abs(dy) > 1e-6):
            continue    # only axis-aligned walls
        # outward normal (map frame): right of the direction for a counter-clockwise polygon
        nx, ny = (dy / length, -dx / length) if ccw else (-dy / length, dx / length)
        # cut the edge at each door on it
        cuts = []
        for (de, dn, width) in doors:
            along = ((de - a[0]) * dx + (dn - a[1]) * dy) / length
            off = abs((de - a[0]) * nx + (dn - a[1]) * ny)
            if off < 0.3 and -0.1 <= along <= length + 0.1:
                cuts.append((along - width / 2 - DOOR_GAP_MARGIN_M, along + width / 2 + DOOR_GAP_MARGIN_M))
        pieces, start = [], 0.0
        for c0, c1 in sorted(cuts):
            if c0 > start + 0.3:
                pieces.append((start, c0))
            start = max(start, c1)
        if length - start > 0.3:
            pieces.append((start, length))
        for s0, s1 in pieces:
            p0 = (a[0] + dx / length * s0, a[1] + dy / length * s0)
            p1 = (a[0] + dx / length * s1, a[1] + dy / length * s1)
            xs = sorted([p0[0] - nx * PLINTH_INSET_M, p1[0] + nx * PLINTH_PROUD_M, p0[0] + nx * PLINTH_PROUD_M, p1[0] - nx * PLINTH_INSET_M])
            ns = sorted([p0[1] - ny * PLINTH_INSET_M, p1[1] + ny * PLINTH_PROUD_M, p0[1] + ny * PLINTH_PROUD_M, p1[1] - ny * PLINTH_INSET_M])
            e0, e1, n0, n1 = xs[0], xs[-1], ns[0], ns[-1]
            out.append(((e0 - centroid[0], -PLINTH_BELOW_M, -(n1 - centroid[1])), (e1 - centroid[0], PLINTH_TOP_M, -(n0 - centroid[1]))))
    return out


def outward_sign(doc, binary, pane):
    """+1 or -1: which way along the pane's normal axis the wall face lies in front of the glass (from the render
    primitive's vertices round the pane)."""
    prim = primitive_of(doc, "LimeRender")
    pos = read_accessor(doc, binary, prim["attributes"]["POSITION"])
    axis, lat = pane["axis"], 2 - pane["axis"]
    best = {1: 0.0, -1: 0.0}
    for p in pos:
        if pane["lo"] - 0.6 <= p[lat] <= pane["hi"] + 0.6 and pane["y0"] - 0.3 <= p[1] <= pane["y1"] + 0.3:
            d = p[axis] - pane["at"]
            for s in (1, -1):
                if 0.1 < s * d < 0.7:
                    best[s] = max(best[s], s * d)
    if best[1] == best[-1]:
        return 0
    return 1 if best[1] > best[-1] else -1


def lintel_boxes(doc, binary):
    out = []
    for p in panes(doc, binary):
        if p["y1"] - p["y0"] > MAX_WINDOW_HEIGHT_M:
            continue
        s = outward_sign(doc, binary, p)
        if s == 0:
            continue
        # the wall face in front of the pane: the outermost render vertex along the normal within the reveal depth
        prim = primitive_of(doc, "LimeRender")
        pos = read_accessor(doc, binary, prim["attributes"]["POSITION"])
        lat = 2 - p["axis"]
        face = p["at"]
        for q in pos:
            if p["lo"] - 0.6 <= q[lat] <= p["hi"] + 0.6 and p["y0"] - 0.3 <= q[1] <= p["y1"] + 0.3 and 0.1 < s * (q[p["axis"]] - p["at"]) < 0.7:
                face = q[p["axis"]] if s * (q[p["axis"]] - face) > 0 else face
        a0, a1 = sorted([face - s * LINTEL_INSET_M, face + s * LINTEL_PROUD_M])
        top = p["y1"] + 0.06    # the opening's head sits a little above the glass
        lo = [0.0, top, 0.0]
        hi = [0.0, top + LINTEL_H_M, 0.0]
        lo[p["axis"]], hi[p["axis"]] = a0, a1
        lo[lat], hi[lat] = p["lo"] - LINTEL_OVERHANG_M, p["hi"] + LINTEL_OVERHANG_M
        out.append((tuple(lo), tuple(hi)))
    return out


def kit_glb(data, footprint, centroid, doors):
    """GLB bytes with the plinth and lintels appended and the glazing's pane ids set. Returns (bytes, report dict)."""
    doc, binary = read_glb(data)
    ids = set_pane_ids(doc, binary)
    plinth = plinth_boxes(footprint, centroid, doors)
    lintels = lintel_boxes(doc, binary)
    added = add_boxes(doc, binary, "CastMineral", plinth + lintels, "CastMineral")
    doc["buffers"][0]["byteLength"] = len(binary)
    report = {"panes": len(ids), "distinct_pane_ids": len(set(ids)), "plinth_boxes": len(plinth), "lintels": len(lintels), "boxes": added}
    return write_glb(doc, binary), report
