"""Plain helpers for import_vale_ground.py (#1188), testable without the editor."""
import math
import re
import struct
import zlib


def tiny_png(width, height, rgba):
    """A width x height PNG, 8-bit RGBA, every pixel rgba (four ints 0..255). Stdlib only."""
    if width <= 0 or height <= 0 or width > 64 or height > 64:
        raise ValueError(f"tiny_png: {width} x {height} is not a small positive size")
    if len(rgba) != 4 or any(not isinstance(v, int) or not 0 <= v <= 255 for v in rgba):
        raise ValueError(f"tiny_png: {rgba!r} is not four bytes")

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    row = b"\x00" + bytes(rgba) * width  # filter 0 (none) then the pixels
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8 bits, colour type 6 (RGBA)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(row * height)) + chunk(b"IEND", b"")


# #1309: beyond the map's edges (the terrain skirt) the clamped maps repeat their edge texels outwards as straight streaks. There
# M_ValeGround reads both maps with a mip bias that grows with the distance outside, so a texel is about OUTSIDE_BLUR times as wide
# as that distance and the ground reaches the maps' mean colour (the 1 x 1 mip) MAP_M / OUTSIDE_BLUR out; the wheel paths fade out
# within TRAFFIC_EDGE_M. import_vale_ground.py builds these formulas into the material's nodes; inside the map both are exactly as before.
MAP_M = 1024.0       # the maps' side in metres (sim x east, y north, origin at the south-west corner)
MAP_TEXELS = 4096    # the maps' side in texels (0.25 m a texel)
OUTSIDE_BLUR = 4.0   # a blurred texel's width per metre outside (1.0 left a fringe of short streaks)
TRAFFIC_EDGE_M = 8.0


def outside_m(x, y):
    """Metres past the map's nearest edge at sim (x, y): the larger of the two axes' distances outside (a corner's diagonal is not
    used), 0 on or inside the map."""
    return max(-x, x - MAP_M, -y, y - MAP_M, 0.0)


def outside_mip_bias(d):
    """The maps' mip bias at d metres outside: log2(d * OUTSIDE_BLUR / texel), never below 0 (exactly 0 inside the map)."""
    return math.log2(max(d * OUTSIDE_BLUR / (MAP_M / MAP_TEXELS), 1.0))


def traffic_share(d):
    """How much of the wheel paths is drawn at d metres outside: 1 inside, 0 from TRAFFIC_EDGE_M out."""
    return min(max(1.0 - d / TRAFFIC_EDGE_M, 0.0), 1.0)


# #1234: a ground trial imports a second pair of maps beside the default ones, under a variant tag, so one build can draw either
# (AContentionMapView::SetValeGroundVariant, Contention.ValeGround). The tag is part of an asset name: letters and digits only.
# ContentionPasture::GroundVariantNames in C++ refuses the same tags (Contention.Pasture.GroundVariant).
VARIANT_MAX = 24
ALBEDO, SUBSTRATE = "T_ValeGround_Albedo", "T_ValeGround_Substrate"


def variant_names(tag):
    """The (albedo, substrate) texture names for a variant tag; ("T_ValeGround_Albedo", "T_ValeGround_Substrate") for no tag."""
    if tag == "":
        return ALBEDO, SUBSTRATE
    if not isinstance(tag, str) or len(tag) > VARIANT_MAX or not re.fullmatch(r"[A-Za-z0-9]+", tag):
        raise ValueError(f"vale ground variant {tag!r}: letters and digits only, at most {VARIANT_MAX}")
    return f"{ALBEDO}_{tag}", f"{SUBSTRATE}_{tag}"


def check_release(ground, record, name):
    """#1234: a delivery's ground.json (a dict) must be the release record the repo keeps for it (name: the record's path, for the
    message); any difference refuses the import before a texture is read."""
    if not isinstance(ground, dict) or not isinstance(record, dict):
        raise ValueError(f"ground.json or {name} is not a JSON object")
    if ground != record:
        keys = sorted(k for k in set(ground) | set(record) if ground.get(k) != record.get(k))
        raise ValueError(f"ground.json differs from {name} in {keys}")
