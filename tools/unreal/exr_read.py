"""A minimal OpenEXR reader for the engine's uncompressed scanline dumps (#705): `HighResShot 1 0 0 0 0 0 1 1` with
`r.SaveEXR.CompressionQuality 0` writes one linear image per buffer (BaseColor, Roughness, WorldNormal, PreTonemapHDRColor...).
No third-party EXR library is installed on the capture machine; this reads HALF and FLOAT channels, compression NONE only,
and raises on anything else. Returns {channel name: float32 array (height, width)}."""
import struct

import numpy as np


def read_exr(path):
    with open(path, "rb") as f:
        data = f.read()
    if struct.unpack_from("<I", data, 0)[0] != 20000630:
        raise ValueError("not an OpenEXR file")
    version = struct.unpack_from("<I", data, 4)[0]
    if version & 0x200 or version & 0x800:
        raise ValueError("tiled or multipart EXR not supported")
    pos, attrs = 8, {}
    while data[pos] != 0:
        end = data.index(b"\0", pos)
        name = data[pos:end].decode()
        pos = end + 1
        end = data.index(b"\0", pos)
        kind = data[pos:end].decode()
        pos = end + 1
        size = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        attrs[name] = (kind, data[pos:pos + size])
        pos += size
    pos += 1
    comp = attrs["compression"][1][0]
    if comp != 0:
        raise ValueError(f"EXR compression {comp} not supported (set r.SaveEXR.CompressionQuality 0)")
    x0, y0, x1, y1 = struct.unpack("<iiii", attrs["dataWindow"][1])
    w, h = x1 - x0 + 1, y1 - y0 + 1
    chans, raw = [], attrs["channels"][1]
    p = 0
    while raw[p] != 0:
        end = raw.index(b"\0", p)
        name = raw[p:end].decode()
        p = end + 1
        ptype = struct.unpack_from("<I", raw, p)[0]
        p += 16     # type, pLinear + reserved, xSampling, ySampling
        chans.append((name, ptype))
    sizes = {0: 4, 1: 2, 2: 4}
    row_bytes = sum(sizes[t] for _, t in chans) * w
    table = pos
    out = {n: np.zeros((h, w), np.float32) for n, _ in chans}
    for i in range(h):
        try:
            off = struct.unpack_from("<Q", data, table + 8 * i)[0]
            y, size = struct.unpack_from("<ii", data, off)
        except struct.error:
            raise ValueError("truncated EXR: scanline table or block header is past the end of the file") from None
        if size != row_bytes or not 0 <= y - y0 < h or off + 8 + row_bytes > len(data):
            raise ValueError("unexpected or truncated scanline")
        q = off + 8
        for name, ptype in chans:
            n = w * sizes[ptype]
            dt = {0: "<u4", 1: "<f2", 2: "<f4"}[ptype]
            out[name][y - y0] = np.frombuffer(data, dtype=dt, count=w, offset=q).astype(np.float32)
            q += n
    return out
