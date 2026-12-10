"""Tests of ruin_kit.py (#633). Run: python -m unittest tools/unreal/test_ruin_kit.py"""
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ruin_kit  # noqa: E402


def make_glb(doc, binary=b"\x00" * 8):
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    chunk_bin = struct.pack("<II", len(binary), 0x004E4942) + binary
    total = 12 + 8 + len(body) + len(chunk_bin)
    return struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(body), 0x4E4F534A) + body + chunk_bin


class StripGlb(unittest.TestCase):
    DOC = {"asset": {"version": "2.0"}, "images": [{"uri": "a"}], "textures": [{"source": 0}], "samplers": [{}],
           "materials": [{"name": "brick_vehicle", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                                                           "metallicFactor": 0.0},
                          "normalTexture": {"index": 1}}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "material": 0}]}]}

    def test_images_and_texture_refs_go_mesh_and_binary_stay(self):
        out = ruin_kit.strip_glb(make_glb(self.DOC, b"12345678"))
        length = struct.unpack_from("<I", out, 12)[0]
        doc = json.loads(out[20:20 + length])
        for key in ("images", "textures", "samplers"):
            self.assertNotIn(key, doc)
        self.assertEqual(doc["materials"][0]["name"], "brick_vehicle")
        self.assertNotIn("baseColorTexture", doc["materials"][0]["pbrMetallicRoughness"])
        self.assertEqual(doc["materials"][0]["pbrMetallicRoughness"]["metallicFactor"], 0.0)
        self.assertNotIn("normalTexture", doc["materials"][0])
        self.assertEqual(doc["meshes"], self.DOC["meshes"])
        self.assertTrue(out.endswith(b"12345678"))
        self.assertEqual(struct.unpack_from("<I", out, 8)[0], len(out))
        self.assertEqual(length % 4, 0)

    def test_not_a_glb(self):
        with self.assertRaises(ValueError):
            ruin_kit.strip_glb(b"x" * 40)

    def test_slot_kind(self):
        self.assertEqual(ruin_kit.slot_kind("brick_ground_residue"), "dust")
        self.assertEqual(ruin_kit.slot_kind("brick_vehicle"), "solid")


class SafeRelative(unittest.TestCase):
    def test_paths(self):
        self.assertTrue(ruin_kit.safe_relative("assets/a/a.glb"))
        for bad in ("../a.glb", "assets/../../a.glb", "/a.glb", "\\a.glb", "C:/a.glb", "", None):
            self.assertFalse(ruin_kit.safe_relative(bad), bad)


class Manifest(unittest.TestCase):
    def asset(self, aid="r14_brick_a", lods=(0, 1, 2), family="brick"):
        return {"id": aid, "family": family, "LODs": [{"lod": l, "file": f"{aid}_{l}.glb"} for l in lods]}

    def test_good(self):
        self.assertEqual(ruin_kit.check_manifest({"assets": [self.asset()], "decals": [{"id": "soot_plume"}]}), [])

    def test_bad_id_repeat_family_lods(self):
        m = {"assets": [self.asset("../x"), self.asset("a"), self.asset("a"), self.asset("b", family="glass"),
                        self.asset("c", lods=(0, 1))], "decals": [{"id": "a b"}]}
        problems = ruin_kit.check_manifest(m)
        self.assertEqual(len(problems), 5, problems)

    def test_file_path_outside_the_kit(self):
        a = self.asset()
        a["LODs"][1]["file"] = "../../x.glb"
        problems = ruin_kit.check_manifest({"assets": [a]})
        self.assertEqual(len(problems), 1, problems)


if __name__ == "__main__":
    unittest.main()
