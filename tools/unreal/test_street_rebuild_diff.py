import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_rebuild_diff as rd  # noqa: E402

HOUSE_PATH = "/Game/Environment/Street/Assets/corner_house/SM_corner_house"


def house(size_z_cm, tris):
    return {"label": "Block_corner_house", "class": "StaticMeshActor", "tags": ["StreetBlockState", "corner_house"],
            "location_m": [21.0, -24.0, 0.0],
            "components": [{"mesh": HOUSE_PATH, "size_cm": [2600, 1300, size_z_cm], "triangles": tris,
                            "materials": ["/Game/Environment/Street/Assets/corner_house/MI_corner_house_roof"], "instances": 0}]}


class RebuildDiffTests(unittest.TestCase):
    def test_same_level_has_no_differences(self):
        self.assertEqual(rd.diff([house(1422, 5000)], [house(1422, 5000)]), [])

    def test_order_does_not_matter(self):
        other = dict(house(100, 1), tags=["StreetAsset", "x"])
        self.assertEqual(rd.diff([house(1422, 5000), other], [other, house(1422, 5000)]), [])

    def test_a_swap_lost_on_rebuild_is_a_difference_at_the_same_asset_path(self):
        # The regression of #599: same actor, same path, same count: the old mesh (9.9 m high, other triangles) stands in it.
        out = rd.diff([house(1422, 5000)], [house(990, 4100)])
        self.assertEqual(len(out), 2)
        self.assertTrue(out[0].startswith("only before:") and "1422" in out[0])
        self.assertTrue(out[1].startswith("only after:") and "990" in out[1])

    def test_a_different_mesh_path_is_a_difference(self):
        moved = house(1422, 5000)
        moved["components"][0]["mesh"] = "/Game/Environment/Street/Assets/other/SM_other"
        self.assertEqual(len(rd.diff([house(1422, 5000)], [moved])), 2)

    def test_a_different_material_or_instance_count_is_a_difference(self):
        a = house(1422, 5000)
        b = house(1422, 5000)
        b["components"][0]["materials"] = ["/Game/Environment/Street/Assets/corner_house/M_StreetAsset_corner_house"]
        c = house(1422, 5000)
        c["components"][0]["instances"] = 3
        self.assertEqual(len(rd.diff([a], [b])), 2)
        self.assertEqual(len(rd.diff([a], [c])), 2)

    def test_an_extra_or_missing_actor_is_a_difference(self):
        self.assertEqual(len(rd.diff([house(1422, 5000)], [])), 1)
        self.assertEqual(len(rd.diff([], [house(1422, 5000), house(1422, 5000)])), 2)

    def test_moving_an_actor_beyond_ten_centimetres_is_a_difference(self):
        moved = house(1422, 5000)
        moved["location_m"] = [21.0, -24.5, 0.0]
        self.assertEqual(len(rd.diff([house(1422, 5000)], [moved])), 2)


if __name__ == "__main__":
    unittest.main()
