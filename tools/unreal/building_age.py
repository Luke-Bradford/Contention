"""Geometry-driven ageing masks for the run-20 buildings (#695). Plain Python + numpy, no `unreal`, so test_building_age.py runs anywhere.

Why: the run's own ageing mask is faint, smooth and the same recipe on every house. Here each mask is computed from the building's OWN
LOD0 geometry and written into the same UV1 charts (2048 px, the GLB's TEXCOORD_1), so nothing about the mesh or its import changes:
every texel is looked up in the mesh (world position, normal, material slot), then
  * rain streaks start at the bottom corners of each window pane (its sill) and below the roof edge above the wall (the eave is found by
    looking up the roof's own height just outside the wall), their length and spacing seeded per window and per wall;
  * a damp band runs up from the ground (strongest on the shaded, north-facing walls) with splash-back at its foot and moss in it;
  * soot sits on the top of each chimney stack, and a dark run-off tongue runs down the roof slope below it;
  * the coat is uneven: faded patches (south walls fade most), places where it has come off (low down, under sills), and a few
    repair patches in a slightly different tone (walls) or newer tiles (roofs), all with a position drawn per building seed;
  * roof moss sits on the shaded (north) slopes.
The master material multiplies each mask by a tiling grain in world space, so edges break up at a fine scale; the masks say WHERE, never how.
Two PNGs per building: Ageing (R dirt and runoff, G moss, B repairs) and Ageing2 (R coat off, G faded, B soot).
Each building differs: seed (the manifest's), plus age and neglect drawn from it. Nothing here is traced from or named after a source.
Usage: python building_age.py <run-20 folder with manifest.json and glb/> <out folder> [building id ...]
"""
import json
import os
import re
import struct
import sys

import numpy as np

SIZE = 2048
ROOF_SLOTS = ("ClayTile", "ProfileSheet")
WALL_SLOTS = ("LimeRender", "FiredBrick", "TimberBoard", "CastMineral")
SLOT_ORDER = ("LimeRender", "ClayTile", "FiredBrick", "TimberBoard", "ProfileSheet", "CastMineral", "PaintedJoinery", "OpaqueGlazing")
EAVE_LOOK_M = 0.30     # how far outside a wall to look for the roof that overhangs it
PLAN_CELL_M = 0.05


# ---------------------------------------------------------------- reading the mesh
def load_glb(path):
    """{slot: {'P': (N,3), 'N': (N,3), 'UV1': (N,2), 'I': (T,3)}} in map metres: x east, y north, z up (the GLB stores E, U, -N)."""
    with open(path, "rb") as f:
        data = f.read()
    length, _ = struct.unpack_from("<II", data, 12)
    doc = json.loads(data[20:20 + length])
    blen, _ = struct.unpack_from("<II", data, 20 + length)
    blob = data[28 + length:28 + length + blen]

    def accessor(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        if view.get("byteStride") not in (None, 0):
            raise ValueError(f"{path}: interleaved accessor (byteStride {view['byteStride']}) is not supported")
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        return np.frombuffer(blob, dtype, a["count"] * width, view.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)

    def to_map(v):
        return np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1).astype(np.float64)

    out = {}
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            slot = doc["materials"][prim["material"]]["name"]
            a = prim["attributes"]
            out[slot] = {"P": to_map(accessor(a["POSITION"])), "N": to_map(accessor(a["NORMAL"])),
                         "UV1": accessor(a["TEXCOORD_1"]).astype(np.float64), "I": accessor(prim["indices"]).reshape(-1, 3).astype(np.int64)}
    return out


# ---------------------------------------------------------------- rasterising
def _triangle_texels(uv, size):
    """Yield (pixel rows, pixel cols, barycentric weights (k,3)) of each triangle of uv (3,2) in 0..1 (v down, as in glTF)."""
    px = uv * size
    lo = np.floor(px.min(axis=0) - 1).astype(int)
    hi = np.ceil(px.max(axis=0) + 1).astype(int)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, size)
    if hi[0] <= lo[0] or hi[1] <= lo[1]:
        return None
    xs, ys = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
    d = (px[1, 1] - px[2, 1]) * (px[0, 0] - px[2, 0]) + (px[2, 0] - px[1, 0]) * (px[0, 1] - px[2, 1])
    if abs(d) < 1e-9:
        return None
    w0 = ((px[1, 1] - px[2, 1]) * (xs - px[2, 0]) + (px[2, 0] - px[1, 0]) * (ys - px[2, 1])) / d
    w1 = ((px[2, 1] - px[0, 1]) * (xs - px[2, 0]) + (px[0, 0] - px[2, 0]) * (ys - px[2, 1])) / d
    w2 = 1.0 - w0 - w1
    tol = -0.5 / max(size * 0.02, 1.0)
    inside = (w0 >= tol) & (w1 >= tol) & (w2 >= tol)
    if not inside.any():
        return None
    rows, cols = np.nonzero(inside)
    weights = np.stack([w0[inside], w1[inside], w2[inside]], axis=1)
    return rows + lo[1], cols + lo[0], weights


def rasterise(prims, size=SIZE):
    """Per UV1 texel: world position (S,S,3), unit normal (S,S,3), slot index into SLOT_ORDER (S,S; -1 = no triangle)."""
    pos = np.zeros((size, size, 3), np.float32)
    nrm = np.zeros((size, size, 3), np.float32)
    slot = np.full((size, size), -1, np.int8)
    for name, prim in prims.items():
        sid = SLOT_ORDER.index(name)
        for tri in prim["I"]:
            hit = _triangle_texels(prim["UV1"][tri], size)
            if hit is None:
                continue
            r, c, w = hit
            pos[r, c] = w @ prim["P"][tri]
            nrm[r, c] = w @ prim["N"][tri]
            slot[r, c] = sid
    length = np.linalg.norm(nrm, axis=2, keepdims=True)
    nrm /= np.maximum(length, 1e-9)
    return pos, nrm, slot


def roof_height_map(prims, cell=PLAN_CELL_M):
    """(origin xy, grid of the highest roof z over each plan cell, NaN where there is no roof)."""
    tris = [(prim["P"][tri]) for s in ROOF_SLOTS if s in prims for prim in [prims[s]] for tri in prim["I"]]
    allp = np.concatenate([prims[s]["P"] for s in prims])
    origin = allp[:, :2].min(axis=0) - 1.0
    shape = np.ceil((allp[:, :2].max(axis=0) + 1.0 - origin) / cell).astype(int)
    grid = np.full((shape[1], shape[0]), np.nan)
    for t in tris:
        xy = (t[:, :2] - origin) / cell
        lo = np.maximum(np.floor(xy.min(axis=0)).astype(int), 0)
        hi = np.minimum(np.ceil(xy.max(axis=0)).astype(int) + 1, shape)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
        d = (xy[1, 1] - xy[2, 1]) * (xy[0, 0] - xy[2, 0]) + (xy[2, 0] - xy[1, 0]) * (xy[0, 1] - xy[2, 1])
        if abs(d) < 1e-9:
            continue
        w0 = ((xy[1, 1] - xy[2, 1]) * (xs - xy[2, 0]) + (xy[2, 0] - xy[1, 0]) * (ys - xy[2, 1])) / d
        w1 = ((xy[2, 1] - xy[0, 1]) * (xs - xy[2, 0]) + (xy[0, 0] - xy[2, 0]) * (ys - xy[2, 1])) / d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any():
            continue
        z = w0 * t[0, 2] + w1 * t[1, 2] + w2 * t[2, 2]
        r, c = np.nonzero(inside)
        cur = grid[r + lo[1], c + lo[0]]
        grid[r + lo[1], c + lo[0]] = np.where(np.isnan(cur), z[inside], np.maximum(cur, z[inside]))
    return origin, grid


def roof_height_at(hm, x, y, cell=PLAN_CELL_M):
    origin, grid = hm
    i = np.floor((y - origin[1]) / cell).astype(int)
    j = np.floor((x - origin[0]) / cell).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < grid.shape[0]) & (j < grid.shape[1])
    out = np.full(x.shape, np.nan)
    out[ok] = grid[i[ok], j[ok]]
    return out


# ---------------------------------------------------------------- features found in the mesh
def _components(tris_xyz):
    """Connected groups of triangles (shared corners). tris_xyz (T,3,3). Returns a list of index arrays."""
    parent = list(range(len(tris_xyz)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    seen = {}
    for t, tri in enumerate(tris_xyz):
        for v in tri:
            key = tuple(np.round(v, 3))
            if key in seen:
                parent[find(t)] = find(seen[key])
            else:
                seen[key] = t
    groups = {}
    for t in range(len(tris_xyz)):
        groups.setdefault(find(t), []).append(t)
    return [np.array(g) for g in groups.values()]


def find_windows(prims):
    """Panes of the OpaqueGlazing slot merged into windows: dicts with centre c (x, y), outward unit normal n (x, y), width w,
    z0 (sill: bottom of the pane), z1 (top)."""
    if "OpaqueGlazing" not in prims:
        return []
    prim = prims["OpaqueGlazing"]
    tris = prim["P"][prim["I"]]
    nrm = prim["N"][prim["I"]].mean(axis=1)
    boxes = []
    for g in _components(tris):
        pts = tris[g].reshape(-1, 3)
        n = nrm[g].mean(axis=0)[:2]
        if np.linalg.norm(n) < 0.5:
            continue    # a skylight or an interior box lid
        n = n / np.linalg.norm(n)
        t = np.array([-n[1], n[0]])
        ts = pts[:, :2] @ t
        boxes.append({"n": n, "t0": ts.min(), "t1": ts.max(), "z0": pts[:, 2].min(), "z1": pts[:, 2].max(),
                      "d": float(pts[:, :2].mean(axis=0) @ n)})
    merged = []
    for b in boxes:    # panes of one window frame, side by side on one wall plane, become one window
        for m in merged:
            if abs(m["n"] @ b["n"]) > 0.95 and abs(m["d"] - b["d"]) < 0.4 and b["t0"] < m["t1"] + 0.15 and b["t1"] > m["t0"] - 0.15 \
                    and b["z0"] < m["z1"] + 0.15 and b["z1"] > m["z0"] - 0.15:
                m["t0"], m["t1"] = min(m["t0"], b["t0"]), max(m["t1"], b["t1"])
                m["z0"], m["z1"] = min(m["z0"], b["z0"]), max(m["z1"], b["z1"])
                break
        else:
            merged.append(dict(b))
    return [{"n": m["n"], "tc": 0.5 * (m["t0"] + m["t1"]), "w": m["t1"] - m["t0"], "z0": m["z0"], "z1": m["z1"], "d": m["d"]} for m in merged]


def find_chimneys(prims, hm):
    """Stacks of the FiredBrick slot that stand clear of the roof: dicts with centre xy, half-width, top z."""
    if "FiredBrick" not in prims:
        return []
    prim = prims["FiredBrick"]
    tris = prim["P"][prim["I"]]
    out = []
    for g in _components(tris):
        pts = tris[g].reshape(-1, 3)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        size = hi[:2] - lo[:2]
        if size.max() > 1.8 or hi[2] - lo[2] < 0.5:
            continue
        c = 0.5 * (lo[:2] + hi[:2])
        roof = roof_height_at(hm, np.array([c[0]]), np.array([c[1]]))[0]
        if np.isnan(roof) or hi[2] - roof < 0.4:
            continue
        out.append({"c": c, "half": 0.5 * float(size.max()), "z1": float(hi[2])})
    return out


# ---------------------------------------------------------------- seeded noise (no state: a hash of the cell)
def _hash(ix, seed):
    h = (ix.astype(np.int64) * 374761393 + seed * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float64) / 65535.0


def noise1(x, period, seed):
    """Smooth 1D value noise 0..1 along x (metres), one lattice cell per `period` metres."""
    u = x / period
    i = np.floor(u)
    f = u - i
    f = f * f * (3 - 2 * f)
    return _hash(i, seed) * (1 - f) + _hash(i + 1, seed) * f


def noise2(x, y, period, seed):
    u, v = x / period, y / period
    i, j = np.floor(u), np.floor(v)
    fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    k = 7919
    a, b = _hash(i + j * k, seed), _hash(i + 1 + j * k, seed)
    c, d = _hash(i + (j + 1) * k, seed), _hash(i + 1 + (j + 1) * k, seed)
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def smooth(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- the masks
def building_character(seed):
    """(age, neglect) from the seed, each 0.7..1.3: how weathered and how uncared-for this building is."""
    rng = np.random.default_rng(seed * 7919 + 13)
    return 0.7 + 0.6 * rng.random(), 0.7 + 0.6 * rng.random()


def ageing_masks(prims, seed, size=SIZE):
    """(ageing (S,S,3), ageing2 (S,S,3)) float 0..1 for one building's meshes."""
    rng = np.random.default_rng(seed)
    age, neglect = building_character(seed)
    pos, nrm, slot = rasterise(prims, size)
    hm = roof_height_map(prims)
    windows = find_windows(prims)
    chimneys = find_chimneys(prims, hm)
    x, y, z = (pos[..., k].astype(np.float64) for k in range(3))
    nx, ny, nz = (nrm[..., k].astype(np.float64) for k in range(3))
    sid = {n: SLOT_ORDER.index(n) for n in SLOT_ORDER}
    is_roof = np.isin(slot, [sid[s] for s in ROOF_SLOTS])
    is_wall = np.isin(slot, [sid[s] for s in WALL_SLOTS]) & (np.abs(nz) < 0.5)
    lime = slot == sid["LimeRender"]
    hl = np.maximum(np.hypot(nx, ny), 1e-6)
    tx, ty = -ny / hl, nx / hl                       # horizontal tangent of the surface
    t = x * tx + y * ty                              # distance along the wall
    shade = 0.5 + 0.5 * ny / hl                      # 1 on a north face, 0 on a south face (the sun is in the south)
    wall_id = np.floor((nx * 3 + ny * 5 + 8) * 7 + (x * nx + y * ny) * 0.5).astype(np.int64)    # one value per wall plane (seeds columns)

    dirt = np.zeros((size, size))
    moss = np.zeros((size, size))
    repair = np.zeros((size, size))
    coat_off = np.zeros((size, size))
    fade = np.zeros((size, size))
    soot = np.zeros((size, size))

    # -- rain streaks below the roof edge: the roof's own height just outside the wall is the eave above this texel
    out_x, out_y = x + nx * EAVE_LOOK_M, y + ny * EAVE_LOOK_M
    roof_h = roof_height_at(hm, out_x, out_y)
    drop = np.where(np.isnan(roof_h), 0.0, roof_h - z)
    under_eave = is_wall & (drop > 0.05)
    col = noise1(t, 0.28, seed + wall_id % 977)
    col2 = noise1(t, 0.9, seed + 31 + wall_id % 977)
    reach = 0.7 + 2.2 * col2 * neglect               # how far down this streak runs
    eave_streak = smooth(0.45, 0.8, col) * np.exp(-np.clip(drop, 0, None) / reach) * smooth(0.0, 0.15, drop)
    dirt += np.where(under_eave, eave_streak * (0.8 + 0.4 * col2) * age, 0.0)
    moss += np.where(under_eave, eave_streak * 0.35 * shade ** 2 * neglect, 0.0)

    # -- streaks below each window: from the sill, strongest at the corners where the water leaves it
    for w in windows:
        near_plane = is_wall & (nx * w["n"][0] + ny * w["n"][1] > 0.9) & (np.abs(x * w["n"][0] + y * w["n"][1] - w["d"]) < 0.4)
        dz = w["z0"] - z
        sel = near_plane & (dz > -0.05) & (dz < 3.2) & (np.abs(t - w["tc"]) < w["w"] / 2 + 0.3)
        if not sel.any():
            continue
        dt = np.abs(t[sel] - w["tc"])
        wseed = int(rng.integers(1, 1 << 20))
        length = (1.5 + 2.5 * rng.random()) * neglect
        corner = np.exp(-((dt - w["w"] / 2) ** 2) / (2 * 0.13 ** 2))
        body = smooth(w["w"] / 2 + 0.25, w["w"] / 2 - 0.05, dt)
        c = noise1(t[sel], 0.22, wseed)
        streak = np.clip(1.2 * corner + 0.9 * body, 0, 1) * (0.45 + 0.55 * smooth(0.2, 0.6, c)) * np.exp(-np.clip(dz[sel], 0, None) / length)
        dirt[sel] += streak * 1.0 * age
        # the reveal under the sill darkens even where no streak runs
        dirt[sel] += np.exp(-np.clip(dz[sel], 0, None) / 0.12) * body * 0.4

    # -- the damp band and splash-back: up from the ground, strongest where the wall stays in shade
    band_top = (0.75 + 0.6 * noise1(t, 0.55, seed + 5 + wall_id % 977)) * (0.7 + 0.6 * shade) * age
    damp = smooth(band_top, 0.0, z) * is_wall
    dirt += damp ** 0.8 * (0.6 + 0.4 * shade)
    dirt += smooth(0.35, 0.0, z) * is_wall * 0.6      # splash-back: mud thrown up by rain
    moss += damp * smooth(0.25, 1.0, shade) ** 1.5 * 0.9 * neglect * smooth(0.45, 0.05, z)

    # -- grime builds up toward the ground and in the shade: a gentle tonal unevenness of the whole coat
    dirt += is_wall * (0.10 + 0.22 * shade) * (0.4 + 0.6 * noise2(t, z, 2.2, seed + 21)) * smooth(4.5, 0.0, z) * age

    # -- soot and run-off: top of each chimney stack, a tongue down the slope below it
    fb = slot == sid["FiredBrick"]
    for ch in chimneys:
        on = fb & (np.abs(x - ch["c"][0]) < ch["half"] + 0.25) & (np.abs(y - ch["c"][1]) < ch["half"] + 0.25)
        soot += np.where(on, smooth(ch["z1"] - 0.9, ch["z1"] - 0.05, z) * 0.9 * age, 0.0)
        rx, ry = x - ch["c"][0], y - ch["c"][1]
        slope_n = np.hypot(nx, ny)
        sx, sy = nx / np.maximum(slope_n, 1e-6), ny / np.maximum(slope_n, 1e-6)      # downslope direction (horizontal part of the normal)
        along = rx * sx + ry * sy
        lat = np.abs(-rx * sy + ry * sx)
        tongue = is_roof & (slope_n > 0.2) & (along > -0.2) & (along < 4.5) & (lat < ch["half"] + 0.35 + 0.1 * np.clip(along, 0, None))
        grain = 0.7 + 0.3 * noise1(lat, 0.08, seed + 77)
        soot += np.where(tongue, np.exp(-np.clip(along, 0, None) / 1.8) * smooth(ch["half"] + 0.45, ch["half"] * 0.5, lat) * grain * 0.65 * age, 0.0)

    # -- roof moss on the shaded slopes, thicker toward the lower edge
    slope_dark = smooth(0.55, 0.95, shade) * (hl > 0.25)
    moss += np.where(is_roof, slope_dark * neglect * 0.9, 0.0)

    # -- uneven coat on the lime-rendered walls
    fade += np.where(lime, smooth(0.9, 0.1, shade) * (0.35 + 0.65 * noise2(t, z, 1.6, seed + 11)), 0.0)
    fade += np.where(lime, 0.5 * smooth(0.55, 0.8, noise2(t, z, 0.55, seed + 12)), 0.0)

    ys_, xs_ = np.nonzero(lime & (z > 0.05))
    if len(ys_):
        # places the coat has come off: mostly low down, some at the corners of windows
        count = int(round((4 + 4 * rng.random()) * neglect))
        order = rng.permutation(len(ys_))
        low = [k for k in order[:20000] if z[ys_[k], xs_[k]] < 1.1][: int(count * 0.7)]
        for k in low:
            _blob(coat_off, t, z, lime, nx, ny, ys_[k], xs_[k], rng, 0.5, 0.35, seed + int(k) % 1000, x, y)
        for w in rng.permutation(len(windows))[: int(count * 0.3)] if windows else []:
            win = windows[w]
            hit = lime & (nx * win["n"][0] + ny * win["n"][1] > 0.9) & (np.abs(t - (win["tc"] + win["w"] / 2)) < 0.2) & (np.abs(z - (win["z0"] - 0.15)) < 0.2)
            hy, hx = np.nonzero(hit)
            if len(hy):
                k = int(rng.integers(len(hy)))
                _blob(coat_off, t, z, lime, nx, ny, hy[k], hx[k], rng, 0.35, 0.3, seed + 500 + int(w), x, y)
        # old repairs: patches with straight edges in a slightly different tone
        for _ in range(int(round((3 + 3 * rng.random()) * neglect))):
            k = int(rng.integers(len(ys_)))
            if 0.4 < z[ys_[k], xs_[k]] < 5.0:
                _rect(repair, t, z, lime, nx, ny, ys_[k], xs_[k], 0.5 + 0.7 * rng.random(), 0.4 + 0.5 * rng.random(), x, y)
    ry_, rx_ = np.nonzero(slot == sid["ClayTile"])
    if len(ry_):
        # a few patches of newer tiles, aligned to the slope
        for _ in range(int(round((3 + 3 * rng.random()) * neglect))):
            k = int(rng.integers(len(ry_)))
            r0, c0 = ry_[k], rx_[k]
            sdir = np.array([nx[r0, c0], ny[r0, c0], 0.0])
            if np.linalg.norm(sdir) < 0.2:
                continue
            _roof_patch(repair, x, y, z, slot == sid["ClayTile"], nx, ny, nz, r0, c0, 0.9 + 0.9 * rng.random(), 0.9 + 0.7 * rng.random())

    ageing = np.stack([dirt, moss, repair], axis=-1)
    ageing2 = np.stack([coat_off, fade, soot], axis=-1)
    covered = slot >= 0
    return (_fill_guard(np.clip(ageing, 0, 1), covered), _fill_guard(np.clip(ageing2, 0, 1), covered))


def _blob(out, t, z, region, nx, ny, r0, c0, rng, rx, rz, seed, x, y):
    """A ragged elliptical patch centred on texel (r0, c0), on the same wall plane."""
    same = region & (nx * nx[r0, c0] + ny * ny[r0, c0] > 0.9) & (np.abs(x * nx[r0, c0] + y * ny[r0, c0] - (x[r0, c0] * nx[r0, c0] + y[r0, c0] * ny[r0, c0])) < 0.3)
    rx *= 0.6 + 0.8 * rng.random()
    rz *= 0.6 + 0.8 * rng.random()
    q = ((t - t[r0, c0]) / rx) ** 2 + ((z - z[r0, c0]) / rz) ** 2
    ragged = 0.7 + 0.6 * noise2(t, z, 0.12, seed)
    out[same] = np.maximum(out[same], smooth(1.0, 0.55, q[same] * (2.0 - ragged[same])))


def _rect(out, t, z, region, nx, ny, r0, c0, width, height, x, y):
    same = region & (nx * nx[r0, c0] + ny * ny[r0, c0] > 0.9) & (np.abs(x * nx[r0, c0] + y * ny[r0, c0] - (x[r0, c0] * nx[r0, c0] + y[r0, c0] * ny[r0, c0])) < 0.3)
    inside = same & (np.abs(t - t[r0, c0]) < width / 2) & (np.abs(z - z[r0, c0]) < height / 2)
    out[inside] = 1.0


def _roof_patch(out, x, y, z, region, nx, ny, nz, r0, c0, width, length):
    n0 = np.array([nx[r0, c0], ny[r0, c0], nz[r0, c0]])
    same = region & (nx * n0[0] + ny * n0[1] + nz * n0[2] > 0.97)
    hn = np.hypot(n0[0], n0[1])
    down = np.array([n0[0] / hn, n0[1] / hn])               # downslope, horizontal part
    side = np.array([-down[1], down[0]])
    rx, ry = x - x[r0, c0], y - y[r0, c0]
    a = (rx * down[0] + ry * down[1]) / max(n0[2], 0.3)      # along the slope, true length
    s = rx * side[0] + ry * side[1]
    out[same & (np.abs(a) < length / 2) & (np.abs(s) < width / 2)] = 1.0


def _fill_guard(img, covered, passes=6):
    """Copy the nearest written texel outward a few texels so mip levels do not bleed black from the chart gaps."""
    img = img.copy()
    have = covered.copy()
    for _ in range(passes):
        grown = have.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            src = np.roll(np.roll(img, dy, axis=0), dx, axis=1)
            sh = np.roll(np.roll(have, dy, axis=0), dx, axis=1)
            take = sh & ~grown
            img[take] = src[take]
            grown |= take
        have = grown
    return img


def write_building(manifest_dir, building, out_dir):
    from PIL import Image
    if not re.fullmatch(r"[A-Za-z0-9_]+", str(building["id"])):
        raise ValueError(f"bad building id {building['id']!r}")
    prims = load_glb(os.path.join(manifest_dir, building["lods"]["lod0"]["glb"]))
    ageing, ageing2 = ageing_masks(prims, int(building["seed"]))
    os.makedirs(out_dir, exist_ok=True)
    for name, img in ((f"{building['id']}_Ageing.png", ageing), (f"{building['id']}_Ageing2.png", ageing2)):
        Image.fromarray(np.clip(img * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out_dir, name))


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    with open(os.path.join(src, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    only = set(sys.argv[3:])
    for b in manifest["buildings"]:
        if only and b["id"] not in only:
            continue
        write_building(src, b, dst)
        print("wrote", b["id"], flush=True)
