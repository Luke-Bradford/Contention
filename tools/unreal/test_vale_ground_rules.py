"""Tests for vale_ground_rules (#1188). Stdlib only."""
import json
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


class VariantNames(unittest.TestCase):
    def test_names(self):
        self.assertEqual(rules.variant_names(""), ("T_ValeGround_Albedo", "T_ValeGround_Substrate"))
        self.assertEqual(rules.variant_names("Furrow"), ("T_ValeGround_Albedo_Furrow", "T_ValeGround_Substrate_Furrow"))
        self.assertEqual(rules.variant_names("Organic2"), ("T_ValeGround_Albedo_Organic2", "T_ValeGround_Substrate_Organic2"))

    def test_refuses_tags_that_are_not_a_name(self):
        for tag in ("Fur row", "../x", "a/b", "x_y", "Furrow\n", "\u00e9t\u00e9", "x" * 25, None, 3):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                rules.variant_names(tag)


class CheckRelease(unittest.TestCase):
    RECORD = {"map_sha256": "ab", "albedo": {"file": "a.png", "sha256": "11"}, "substrate": {"file": "s.png", "sha256": "22"}}

    def test_same_record_passes(self):
        rules.check_release(json.loads(json.dumps(self.RECORD)), self.RECORD, "furrow_release.json")

    def test_any_difference_refuses(self):
        for change in ({"map_sha256": "ac"}, {"albedo": {"file": "a.png", "sha256": "12"}}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "differs from furrow_release.json"):
                rules.check_release({**self.RECORD, **change}, self.RECORD, "furrow_release.json")
        with self.assertRaisesRegex(ValueError, "differs"):
            rules.check_release({k: v for k, v in self.RECORD.items() if k != "substrate"}, self.RECORD, "r.json")
        with self.assertRaisesRegex(ValueError, "not a JSON object"):
            rules.check_release([], self.RECORD, "r.json")


if __name__ == "__main__":
    unittest.main()
