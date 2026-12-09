"""Tests for street_standins.py (#548).

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import unittest

import street_standins

PROPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "pipeline", "street_props.json")
RUN_LENGTH_M = 22.0  # the wall run's nominal length (docs/art/asset-pipeline.md): size_m x is 22.08


def surfaces_of_street():
    """BOXES' surfaces as setup_street_map.py lists them: ground slabs, then the stand-ins."""
    return ["asphalt", "pavement", "verge"] + [surface for surface, _ids in street_standins.LAYOUT]


class StandInIdsTest(unittest.TestCase):
    def test_the_last_six_boxes_are_the_stand_ins(self):
        surfaces = surfaces_of_street()
        ids = street_standins.stand_in_ids(surfaces)
        self.assertEqual(sorted(ids), list(range(3, 9)))
        self.assertEqual(ids[3], ("yard_wall_a", "yard_wall_b"))
        self.assertEqual(ids[4], ("yard_wall_c", "yard_wall_d"))
        self.assertEqual(ids[5], ("panel_block_a",))
        self.assertEqual(ids[8], ("corner_house",))
        self.assertEqual(ids[7], ("corner_house",))  # the house and its roof

    def test_a_box_added_after_the_stand_ins_is_refused(self):
        with self.assertRaises(ValueError):
            street_standins.stand_in_ids(surfaces_of_street() + ["verge"])

    def test_a_missing_or_reordered_wall_is_refused(self):
        surfaces = surfaces_of_street()
        with self.assertRaises(ValueError):
            street_standins.stand_in_ids(surfaces[:3] + surfaces[4:])  # one wall slab dropped
        swapped = surfaces[:3] + surfaces[5:7] + surfaces[3:5] + surfaces[7:]
        with self.assertRaises(ValueError):
            street_standins.stand_in_ids(swapped)
        with self.assertRaises(ValueError):
            street_standins.stand_in_ids(["verge"])  # fewer boxes than stand-ins


class WallBoxesTest(unittest.TestCase):
    def test_the_slabs_keep_the_blockouts_extents(self):
        south, north = street_standins.wall_boxes()
        self.assertEqual(south, ("wall", -8.2, 12.0, 0.18, 44.0, 2.3, 0.0))
        self.assertEqual(north, ("wall", -8.2, 62.0, 0.18, 44.0, 2.3, 0.0))

    def test_the_gap_between_the_slabs_is_where_a_panel_has_gone(self):
        (_y0a, y1a, _ids_a), (y0b, _y1b, _ids_b) = street_standins.WALL_SLABS
        self.assertLess(y1a, y0b)


class WallRunsTest(unittest.TestCase):
    """The art lane's places (tools/art/pipeline/street_props.json) against the slabs they replace."""

    @classmethod
    def setUpClass(cls):
        with open(PROPS, encoding="utf-8") as f:
            cls.assets = {a["id"]: a for a in json.load(f)["assets"]}

    def test_every_wall_run_is_in_a_slab_and_every_slab_run_is_in_the_props(self):
        in_props = sorted(i for i in self.assets if i.startswith("yard_wall_"))
        in_slabs = sorted(i for _y0, _y1, ids in street_standins.WALL_SLABS for i in ids)
        self.assertEqual(in_props, in_slabs)

    def test_each_run_lies_on_the_wall_line_inside_the_slab_that_carries_its_id(self):
        for y0, y1, ids in street_standins.WALL_SLABS:
            for asset_id in ids:
                places = self.assets[asset_id]["place"]
                self.assertEqual(len(places), 1, asset_id)
                x, y, _yaw = places[0]
                self.assertAlmostEqual(x, street_standins.WALL_X, msg=asset_id)
                self.assertGreaterEqual(y - RUN_LENGTH_M / 2, y0 - 0.1, asset_id)
                self.assertLessEqual(y + RUN_LENGTH_M / 2, y1 + 0.1, asset_id)

    def test_the_runs_of_a_slab_fill_it(self):
        for y0, y1, ids in street_standins.WALL_SLABS:
            centres = sorted(self.assets[i]["place"][0][1] for i in ids)
            self.assertAlmostEqual(centres[0] - RUN_LENGTH_M / 2, y0, delta=0.1)
            self.assertAlmostEqual(centres[-1] + RUN_LENGTH_M / 2, y1, delta=0.1)


if __name__ == "__main__":
    unittest.main()
