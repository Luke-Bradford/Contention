"""Plain helpers for import_vale_ground.py (#1188), testable without the editor."""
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
