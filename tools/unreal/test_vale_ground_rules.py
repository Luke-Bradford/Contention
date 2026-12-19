"""Tests for vale_ground_rules (#1188). Stdlib only."""
import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vale_ground_rules as rules  # noqa: E402


def chunks(png):
    out, i = [], 8
    while i < len(png):
        (n,) = struct.unpack(">I", png[i:i + 4])
        kind, data = png[i + 4:i + 8], png[i + 8:i + 8 + n]
        (crc,) = struct.unpack(">I", png[i + 8 + n:i + 12 + n])
        out.append((kind, data, crc == (zlib.crc32(kind + data) & 0xFFFFFFFF)))
        i += 12 + n
    return out


class TinyPng(unittest.TestCase):
    def test_decodes_to_the_pixels(self):
        png = rules.tiny_png(4, 3, (255, 0, 7, 255))
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        parts = chunks(png)
        self.assertEqual([k for k, _, _ in parts], [b"IHDR", b"IDAT", b"IEND"])
        self.assertTrue(all(ok for _, _, ok in parts))
        self.assertEqual(struct.unpack(">IIBBBBB", parts[0][1]), (4, 3, 8, 6, 0, 0, 0))
        raw = zlib.decompress(parts[1][1])
        self.assertEqual(raw, (b"\x00" + bytes((255, 0, 7, 255)) * 4) * 3)

    def test_refuses_bad_input(self):
        for args in ((0, 4, (0, 0, 0, 0)), (4, 65, (0, 0, 0, 0)), (4, 4, (0, 0, 0)), (4, 4, (0, 0, 0, 256)), (4, 4, (0, 0, 0, 1.0))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                rules.tiny_png(*args)


if __name__ == "__main__":
    unittest.main()
