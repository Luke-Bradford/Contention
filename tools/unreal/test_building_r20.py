"""Tests of building_r20.py (#683). Run: python -m unittest tools/unreal/test_building_r20.py"""
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_r20  # noqa: E402


def good_building(bid="farmhouse"):
    lods = {lod: {"glb": f"glb/{bid}_{lod}.glb", "material_slots": ["LimeRender", "ClayTile"]}
            for lod in building_r20.LODS}
    return {"id": bid, "lods": lods, "ageing_mask": {"file": f"textures/ageing/{bid}_ageing.png"},
            "centroid_map_m": [1.0, 2.0], "footprint_map_m": [[0, 0], [1, 0], [1, 1]]}


def good_manifest():
    return {"shared_texture_sets": {k: {} for k in building_r20.SETS},
            "buildings": [good_building(f"b{i}") for i in range(building_r20.EXPECTED_BUILDINGS)]}


def make_glb(doc):
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    return struct.pack("<III", 0x46546C67, 2, 20 + len(body)) + struct.pack("<II", len(body), 0x4E4F534A) + body


class Manifest(unittest.TestCase):
    def test_good_manifest_passes(self):
        self.assertEqual(building_r20.check_manifest(good_manifest()), [])

    def test_wrong_count_bad_id_and_escaping_paths_are_reported(self):
        m = good_manifest()
        m["buildings"][0]["id"] = "../x"
        m["buildings"][1]["lods"]["lod1"]["glb"] = "../outside.glb"
        m["buildings"][2]["lods"]["lod0"]["material_slots"].append("Mystery")
        m["buildings"].pop()
        text = " ".join(building_r20.check_manifest(m))
        self.assertIn("expected 11", text)
        self.assertIn("bad building id", text)
        self.assertIn("leaves the folder", text)
        self.assertIn("Mystery", text)

    def test_every_set_has_a_repair_tint(self):
        self.assertEqual(set(building_r20.REPAIR_TINT), set(building_r20.SETS))


class Geometry(unittest.TestCase):
    def test_glb_bounds_union_of_primitives(self):
        doc = {"accessors": [{"min": [-1, 0, -2], "max": [1, 3, 2]}, {"min": [-3, 0, 0], "max": [0, 5, 1]}],
               "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}, {"attributes": {"POSITION": 1}}]}]}
        lo, hi = building_r20.glb_bounds(make_glb(doc))
        self.assertEqual((lo, hi), ([-3, 0, -2], [1, 5, 2]))
        self.assertEqual(building_r20.sorted_extents(lo, hi), [4, 4, 5])

    def test_area_centroid_of_an_l_shape(self):
        # A 2x1 box (centroid 1, .5) plus a 1x1 box (.5, 1.5): both coordinates 5/6.
        poly = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
        cx, cy = building_r20.area_centroid(poly)
        self.assertAlmostEqual(cx, 5.0 / 6.0, places=6)
        self.assertAlmostEqual(cy, 5.0 / 6.0, places=6)


if __name__ == "__main__":
    unittest.main()
