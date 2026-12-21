"""Tests for vale_ground_rules (#1188). Stdlib only."""
import ast
import hashlib
import json
import math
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


class Releases(unittest.TestCase):
    """#1283: every release record import_vale_ground.py checks a delivery against (RELEASES, read from its source: the script
    imports unreal) is in the repo and has the layout verify() accepts, for the Vale map the game loads."""
    ROOT = Path(__file__).resolve().parents[2]

    def releases(self):
        tree = ast.parse((self.ROOT / "tools/unreal/import_vale_ground.py").read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == ["RELEASES"]:
                return ast.literal_eval(node.value)
        self.fail("import_vale_ground.py has no RELEASES")

    def test_records(self):
        releases = self.releases()
        self.assertEqual(set(releases), {"Furrow916Kit", "Fallow916Kit"})
        lf = (self.ROOT / "data/maps/brodek_vale/map.json").read_bytes().replace(b"\r\n", b"\n")
        maps = {hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()}
        for folder, rel in releases.items():
            with self.subTest(folder=folder):
                record = json.loads((self.ROOT / rel).read_text(encoding="utf-8"))
                self.assertEqual((record["channels"], record["origin"], record["pixels_per_m"]), (["roughness", "soil", "moisture"], "southwest", 4))
                self.assertIn(record["map_sha256"], maps)
                for key in ("albedo", "substrate"):
                    self.assertEqual(Path(record[key]["file"]).name, record[key]["file"])
                    self.assertRegex(record[key]["sha256"], r"^[0-9a-f]{64}$")

    def test_records_tell_deliveries_apart(self):
        # One delivery's ground.json must not pass against another's record: their maps differ, so the import would refuse it.
        records = {rel: json.loads((self.ROOT / rel).read_text(encoding="utf-8")) for rel in self.releases().values()}
        for rel, record in records.items():
            for other, other_record in records.items():
                if other != rel:
                    with self.subTest(ground=rel, record=other), self.assertRaisesRegex(ValueError, r"differs from .*\['albedo', 'substrate'\]"):
                        rules.check_release(record, other_record, other)


class Outside(unittest.TestCase):
    """#1309: the blur past the map's edges."""

    def test_distance_outside(self):
        for x, y in ((0.0, 0.0), (512.0, 512.0), (1024.0, 1024.0), (0.0, 1024.0)):
            self.assertEqual(rules.outside_m(x, y), 0.0, (x, y))
        self.assertEqual(rules.outside_m(1030.0, 500.0), 6.0)    # east
        self.assertEqual(rules.outside_m(-5.0, 300.0), 5.0)      # west
        self.assertEqual(rules.outside_m(500.0, 1100.0), 76.0)   # north
        self.assertEqual(rules.outside_m(200.0, -40.0), 40.0)    # south
        self.assertEqual(rules.outside_m(-3.0, -7.0), 7.0)       # a corner: the larger axis

    def test_bias(self):
        texel = rules.MAP_M / rules.MAP_TEXELS
        self.assertEqual(texel, 0.25)
        self.assertEqual(rules.outside_mip_bias(0.0), 0.0)       # inside: the maps read as before
        self.assertEqual(rules.outside_mip_bias(texel / rules.OUTSIDE_BLUR), 0.0)  # within a texel of the edge
        # d metres out, a texel about OUTSIDE_BLUR * d wide.
        for d in (1.0, 16.0, 64.0):
            self.assertAlmostEqual(texel * 2 ** rules.outside_mip_bias(d), rules.OUTSIDE_BLUR * d)
        # MAP_M / OUTSIDE_BLUR out: the 1 x 1 mip, the maps' mean colour.
        self.assertEqual(rules.outside_mip_bias(rules.MAP_M / rules.OUTSIDE_BLUR), math.log2(rules.MAP_TEXELS))

    def test_traffic_share(self):
        self.assertEqual(rules.traffic_share(0.0), 1.0)
        self.assertEqual(rules.traffic_share(4.0), 0.5)
        self.assertEqual(rules.traffic_share(rules.TRAFFIC_EDGE_M), 0.0)
        self.assertEqual(rules.traffic_share(500.0), 0.0)

    def test_material_uses_these_numbers(self):
        # The material script builds the formulas from this module's constants, not copies of them.
        src = (Path(__file__).resolve().parent / "import_vale_ground.py").read_text(encoding="utf-8")
        for name in ("MAP_M = vale_ground_rules.MAP_M", "vale_ground_rules.MAP_TEXELS", "vale_ground_rules.OUTSIDE_BLUR",
                     "vale_ground_rules.TRAFFIC_EDGE_M"):
            self.assertIn(name, src)
        for copy in ("OUTSIDE_BLUR =", "TRAFFIC_EDGE_M =", "MAP_TEXELS ="):
            self.assertNotIn(copy, src)


if __name__ == "__main__":
    unittest.main()
