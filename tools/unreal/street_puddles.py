"""The look-dev street's puddles (#606, stamps of art round 11): eight irregular puddle stamps (a coverage map and a depth map
each, D:/Contention/work/assets-r11/puddle_masks) placed in low spots and drawn into two mask textures that the road and yard-ground
materials read by world position. Replaces the long regular strips the road's gutter band drew. Plain Python, no Unreal, so
the rules have tests (test_street_puddles.py); street_ground.py puts the textures on the materials.

Everything is in metres on the street's own axes (x east, y north); yaw is anticlockwise from east.

A mask covers a rectangle of the street at `res` metres a pixel; its red channel is the water's coverage (0 dry, 255 wet) and
its green the depth below the water's surface (0 at the rim, 255 at DEPTH_MAX_MM), the stamps' own maps combined with max where
they overlap (the art pipeline's rule). Outside the rectangle, and in a stamp's dry margin, both are 0 (the material clamps).

  ROAD_MASK  the carriageway: road stamps in the lanes (around the wheel tracks, none on the crown) and kerb stamps in the
             gutters, as the stamp README says: groups with dry stretches between.
  YARD_MASK  the yards: hollows and pockets in the low ground beside the hard surfaces and where the fighting was.
"""
import json
import math
import random
import struct
import zlib

DEPTH_MAX_MM = 31.0       # the deepest of the stamps (spalled_bowl): a stamp's depth map is scaled to it
SOURCE_PX = 256           # a stamp's maps are read at this size (the files are 1024 px: box-averaged down)
# (id, surface, full extent in metres (x, y), max depth in mm): stamps.json of the art pack.
STAMPS = {
    "spalled_bowl": ("road", (2.05, 1.70), 31.0),
    "broken_gutter": ("kerb", (2.95, 1.30), 19.0),
    "linked_potholes": ("road", (2.45, 1.95), 29.0),
    "wheel_track_pockets": ("road", (3.10, 1.30), 15.0),
    "yard_hollow": ("yard", (3.90, 2.85), 27.0),
    "mud_pockets": ("yard", (2.85, 2.20), 17.0),
    "cracked_pavement": ("kerb", (2.05, 1.55), 13.0),
    "ragged_patch": ("road", (1.75, 1.59), 22.0),
}
SCALE = (0.7, 1.3)        # each axis of a stamp, independently
ROAD_MASK = {"x0": -4.5, "x1": 4.5, "y0": -60.0, "y1": 180.0, "res": 0.03}
YARD_MASK = {"x0": -75.0, "x1": 85.0, "y0": -55.0, "y1": 175.0, "res": 0.08}
MAX_PX = 8192             # the engine's texture size limit

# Road: stamps per 100 m^2 of lane, in clusters at least CLUSTER_GAP_M apart (dry stretches between), none within CROWN_M of
# the centre line, centres within LANE_M of it; the wheel-track stamp is turned along the traffic.
ROAD_RATE = 4.0
ROAD_CLUSTER = (1, 2)     # stamps in a cluster (the second within PAIR_M of the first)
PAIR_M = 1.6
CLUSTER_GAP_M = 3.0
CROWN_M = 0.8
LANE_M = 4.1
ROAD_IDS = ("spalled_bowl", "linked_potholes", "wheel_track_pockets", "ragged_patch")
ROAD_WEIGHTS = (0.25, 0.25, 0.3, 0.2)
# Kerb: along each gutter, in 10 m stretches of which KERB_WET_SHARE are wet, KERB_GROUPS groups (one or two stamps) in each.
KERB_SEGMENT_M = 10.0
KERB_WET_SHARE = 0.5
KERB_GROUPS = (2, 3)
KERB_IDS = ("broken_gutter", "cracked_pavement")
KERB_WEIGHTS = (0.65, 0.35)
GUTTER_AT_M = 0.55        # a kerb stamp's centre this far inside the kerb
# Yard: candidate sites per 100 m^2, accepted by how low the ground is (near a hard surface, or where the damage is).
YARD_RATE = 3.0
YARD_NEAR_M = 14.0        # the ground is wet to this far from the hard surface (street_ground.GROUND["wet"]["reach"])
YARD_PARTNER_SHARE = 0.5
YARD_PARTNER_M = (2.0, 3.0)
YARD_MAIN_SHARE = 0.6     # of the sites that are the big hollow (the rest are pockets)
MAX_STAMPS = 1200


class PuddleError(ValueError):
    """The inputs handed to this module are not usable."""


def _finite(values, what):
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
        raise PuddleError(f"{what}: {values!r} has a value that is not a finite number")


def check_mask(mask, what):
    """The mask's size in pixels (w, h), or PuddleError."""
    _finite([mask[k] for k in ("x0", "x1", "y0", "y1", "res")], what)
    if mask["x1"] <= mask["x0"] or mask["y1"] <= mask["y0"] or mask["res"] <= 0.0:
        raise PuddleError(f"{what}: {mask!r} is empty")
    w = math.ceil((mask["x1"] - mask["x0"]) / mask["res"])
    h = math.ceil((mask["y1"] - mask["y0"]) / mask["res"])
    if w > MAX_PX or h > MAX_PX:
        raise PuddleError(f"{what}: {w} x {h} pixels is over the engine's {MAX_PX} limit")
    return w, h


def _smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _inside(x, y, rects, margin=0.0):
    return any(x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin for x0, y0, x1, y1 in rects)


def _stamp(rng, stamp_id, x, y, yaw):
    sx, sy = rng.uniform(*SCALE), rng.uniform(*SCALE)
    return {"id": stamp_id, "x": x, "y": y, "yaw_deg": yaw, "sx": sx, "sy": sy}


def road_stamps(rng, road_half_m, y0, y1):
    """Road stamps (lane) and kerb stamps (gutter) of the carriageway: [{"id", "x", "y", "yaw_deg", "sx", "sy"}]."""
    out = []
    lane = min(LANE_M, road_half_m - 0.4)
    area = 2.0 * (lane - CROWN_M) * (y1 - y0)
    centres = []
    for _ in range(int(ROAD_RATE * area / 100.0 / 1.5) * 6):   # tries: about 1.5 stamps a cluster
        if len(centres) >= int(ROAD_RATE * area / 100.0 / 1.5):
            break
        side = rng.choice((-1.0, 1.0))
        x, y = side * rng.uniform(CROWN_M, lane), rng.uniform(y0, y1)
        n = rng.randint(*ROAD_CLUSTER)
        pick = rng.choices(ROAD_IDS, weights=ROAD_WEIGHTS, k=2)
        yaws = [rng.uniform(0.0, 360.0), rng.uniform(0.0, 360.0)]
        offset = (rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0))
        if any(math.hypot(x - cx, y - cy) < CLUSTER_GAP_M for cx, cy in centres):
            continue
        centres.append((x, y))
        for k in range(n):
            sid = pick[k]
            yaw = 90.0 + yaws[k] / 360.0 * 16.0 - 8.0 if sid == "wheel_track_pockets" else yaws[k]
            px = x + (offset[0] * PAIR_M if k else 0.0)
            py = y + (offset[1] * PAIR_M if k else 0.0)
            if abs(px) < CROWN_M:
                px = math.copysign(CROWN_M, x)
            out.append(_stamp(rng, sid, px, py, yaw))
    for side in (-1.0, 1.0):
        y = y0
        while y < y1:
            end = min(y + KERB_SEGMENT_M, y1)
            wet = rng.random() < KERB_WET_SHARE
            groups = rng.randint(*KERB_GROUPS)
            picks = [(rng.uniform(y, end), rng.choices(KERB_IDS, weights=KERB_WEIGHTS)[0], rng.uniform(-6.0, 6.0),
                      rng.random() < 0.3, rng.uniform(-0.2, 0.2)) for _ in range(groups)]
            if wet:
                for gy, sid, yaw_jitter, pair, across in picks:
                    at = side * (road_half_m - GUTTER_AT_M + across)
                    out.append(_stamp(rng, sid, at, gy, 90.0 + yaw_jitter))
                    if pair:
                        out.append(_stamp(rng, "cracked_pavement", at, gy + 1.8, 90.0 - yaw_jitter))
            y = end
    return out


def yard_stamps(rng, yards, keep_out, damage, hard):
    """Yard hollows and pockets: candidate sites at YARD_RATE per 100 m^2, accepted by how wet the ground is there (near
    `hard`, the road's and pavements' rectangles, or where `damage` is). Seeded: a rejection draws no extra numbers."""
    out = []
    for x0, y0, x1, y1 in yards:
        for _ in range(int(YARD_RATE * (x1 - x0) * (y1 - y0) / 100.0)):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            accept, kind, yaw, partner, angle, dist = (rng.random(), rng.random(), rng.uniform(0.0, 360.0), rng.random(),
                                                       rng.uniform(0.0, 2.0 * math.pi), rng.uniform(*YARD_PARTNER_M))
            near = 1.0 - _smooth(0.0, YARD_NEAR_M, min(_distance_to_rect(x, y, r) for r in hard))
            hit = sum(w * _smooth(0.0, 1.0, 1.0 - math.hypot(x - dx, y - dy) / r) for dx, dy, r, w in damage)
            wet = max(near, min(1.0, hit))
            if accept >= wet * 0.8 or _inside(x, y, keep_out, 1.0):
                continue
            out.append(_stamp(rng, "yard_hollow" if kind < YARD_MAIN_SHARE else "mud_pockets", x, y, yaw))
            if partner < YARD_PARTNER_SHARE:
                px, py = x + math.cos(angle) * dist, y + math.sin(angle) * dist
                if not _inside(px, py, keep_out, 1.0):
                    out.append(_stamp(rng, "mud_pockets", px, py, yaw + 90.0))
    return out


def _distance_to_rect(x, y, rect):
    x0, y0, x1, y1 = rect
    return math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1))


def plan(road_half_m, road_y, yards, keep_out, damage, hard, seed=606):
    """(road stamps, yard stamps). road_y is the carriageway's (south, north) ends; hard the rectangles of the hard surfaces
    the yards' ground is wet beside. PuddleError when an input is not usable or there would be more than MAX_STAMPS."""
    _finite([road_half_m, *road_y], "road")
    if road_half_m < 2.0 or road_y[1] <= road_y[0]:
        raise PuddleError(f"road: half width {road_half_m!r}, ends {road_y!r}")
    for rect in (*yards, *keep_out, *hard):
        _finite(rect, "rectangle")
        if len(rect) != 4 or rect[2] <= rect[0] or rect[3] <= rect[1]:
            raise PuddleError(f"rectangle {rect!r} is not (x0, y0, x1, y1) with x0 < x1 and y0 < y1")
    for d in damage:
        _finite(d, "damage")
    rng = random.Random(seed)
    road = road_stamps(rng, road_half_m, road_y[0], road_y[1])
    yard = yard_stamps(rng, yards, keep_out, damage, hard)
    if len(road) + len(yard) > MAX_STAMPS:
        raise PuddleError(f"{len(road) + len(yard)} stamps: at most {MAX_STAMPS}")
    return road, yard


# --- the stamps' images -------------------------------------------------------------------------------------------

def decode_png(data):
    """(width, height, rows) of a non-interlaced grey PNG (bit depth 8 or 16): rows are lists of ints. PuddleError for
    anything else."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PuddleError("not a PNG")
    pos, idat, header = 8, [], None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        pos += 12 + length
    if header is None:
        raise PuddleError("no IHDR")
    w, h, depth, colour, _comp, _filter, interlace = header
    if colour != 0 or depth not in (8, 16) or interlace != 0:
        raise PuddleError(f"expected a non-interlaced 8 or 16 bit grey PNG, got colour {colour}, depth {depth}, interlace {interlace}")
    raw = zlib.decompress(b"".join(idat))
    bpp, stride = depth // 8, w * (depth // 8)
    rows, prev = [], bytearray(stride)
    for r in range(h):
        kind = raw[r * (stride + 1)]
        line = bytearray(raw[r * (stride + 1) + 1:(r + 1) * (stride + 1)])
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif kind != 0:
            raise PuddleError(f"unknown PNG filter {kind}")
        prev = line
        rows.append(list(line) if depth == 8 else [(line[i] << 8) | line[i + 1] for i in range(0, stride, 2)])
    return w, h, rows


def encode_png_rgb(w, h, rgb):
    """The bytes of an 8-bit RGB PNG of w x h pixels; rgb is a bytearray of 3 * w * h."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    stride = w * 3
    raw = b"".join(b"\x00" + bytes(rgb[r * stride:(r + 1) * stride]) for r in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def reduce_image(w, h, rows, size, scale):
    """rows (ints) box-averaged to size x size floats, each value divided by scale (so 0..1)."""
    fx, fy = w // size, h // size
    area = fx * fy * scale
    return [[sum(sum(rows[y * fy + j][x * fx:(x + 1) * fx]) for j in range(fy)) / area for x in range(size)]
            for y in range(size)]


def load_stamp(folder, stamp_id):
    """(alpha, depth): two SOURCE_PX x SOURCE_PX lists of rows of floats 0..1 from <folder>/<id>_alpha.png and _depth.png."""
    images = []
    for suffix, scale in (("alpha", 255.0), ("depth", 65535.0)):
        with open(f"{folder}/{stamp_id}_{suffix}.png", "rb") as f:
            w, h, rows = decode_png(f.read())
        if w % SOURCE_PX or h % SOURCE_PX:
            raise PuddleError(f"{stamp_id}_{suffix}.png is {w} x {h}: not a multiple of {SOURCE_PX}")
        images.append(reduce_image(w, h, rows, SOURCE_PX, scale))
    return images[0], images[1]


def _sample(img, u, v):
    """Bilinear lookup of an image's rows at (u, v) in 0..1; 0 outside."""
    n = len(img)
    fx, fy = u * n - 0.5, v * n - 0.5
    if fx < -1.0 or fy < -1.0 or fx > n or fy > n:
        return 0.0
    x0, y0 = math.floor(fx), math.floor(fy)
    tx, ty = fx - x0, fy - y0
    total = 0.0
    for dy, wy in ((0, 1.0 - ty), (1, ty)):
        for dx, wx in ((0, 1.0 - tx), (1, tx)):
            xx, yy = x0 + dx, y0 + dy
            if 0 <= xx < n and 0 <= yy < n:
                total += img[yy][xx] * wx * wy
    return total


def rasterise(mask, stamps, images):
    """The mask's pixels as a bytearray of RGB (w * h * 3): red the coverage, green the depth, blue 0. stamps: the plan's
    dicts for this mask; images: {id: (alpha, depth)} from load_stamp. A stamp's rectangle is its extent (STAMPS) times
    its sx, sy, turned by its yaw about its centre; stamps overlapping combine with max."""
    w, h = check_mask(mask, "mask")
    red, green = bytearray(w * h), bytearray(w * h)
    res = mask["res"]
    for s in stamps:
        _surface, (ex, ey), depth_mm = STAMPS[s["id"]]
        ex, ey = ex * s["sx"], ey * s["sy"]
        alpha, depth = images[s["id"]]
        a = math.radians(s["yaw_deg"])
        ca, sa = math.cos(a), math.sin(a)
        reach = math.hypot(ex, ey) / 2.0
        c0 = max(0, int((s["x"] - reach - mask["x0"]) / res))
        c1 = min(w, int((s["x"] + reach - mask["x0"]) / res) + 2)
        r0 = max(0, int((mask["y1"] - s["y"] - reach) / res))
        r1 = min(h, int((mask["y1"] - s["y"] + reach) / res) + 2)
        gain = depth_mm / DEPTH_MAX_MM * 255.0
        for r in range(r0, r1):
            py = mask["y1"] - (r + 0.5) * res - s["y"]
            for c in range(c0, c1):
                px = mask["x0"] + (c + 0.5) * res - s["x"]
                u = (px * ca + py * sa) / ex + 0.5
                v = (-px * sa + py * ca) / ey + 0.5
                if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
                    continue
                cover = _sample(alpha, u, 1.0 - v)
                if cover <= 0.0:
                    continue
                i = r * w + c
                red[i] = max(red[i], min(255, int(cover * 255.0 + 0.5)))
                green[i] = max(green[i], min(255, int(_sample(depth, u, 1.0 - v) * gain + 0.5)))
    rgb = bytearray(w * h * 3)
    rgb[0::3] = red
    rgb[1::3] = green
    return rgb


def bake(folder, out_dir, road, yard):
    """Write the two mask PNGs (road.png, yard.png) under out_dir from the stamps' maps in folder; returns their paths.
    Every stamp image is read before anything is written."""
    needed = sorted({s["id"] for s in (*road, *yard)})
    images = {sid: load_stamp(folder, sid) for sid in needed}
    paths = {}
    for name, mask, stamps in (("road", ROAD_MASK, road), ("yard", YARD_MASK, yard)):
        w, h = check_mask(mask, name)
        rgb = rasterise(mask, stamps, images)
        path = f"{out_dir}/T_StreetPuddles_{name}.png"
        with open(path, "wb") as f:
            f.write(encode_png_rgb(w, h, rgb))
        paths[name] = path
    return paths


def catalog(folder):
    """The stamps.json of the art pack as {id: (surface, extent, max depth mm)}, to compare with STAMPS."""
    with open(f"{folder}/stamps.json", encoding="utf-8") as f:
        return {s["id"]: (s["typical_surface"], tuple(s["recommended_extent_m"]), float(s["max_depth_mm"]))
                for s in json.load(f)["stamps"]}
