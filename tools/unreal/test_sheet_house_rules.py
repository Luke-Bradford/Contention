"""Tests of the sheet houses' placement rules (#746). Run: python -m unittest tools/unreal/test_sheet_house_rules.py"""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sheet_house_rules as R  # noqa: E402

SPECS = os.path.join(HERE, "..", "art", "sheet_house", "specs")


class Houses(unittest.TestCase):
    def test_a_list_of_plain_ids(self):
        self.assertEqual(R.parse_houses("house_yellow,house_sw"), ["house_yellow", "house_sw"])

    def test_an_id_that_could_reach_another_path_is_refused(self):
        for bad in ("../x", "a b", "a/b", "house.yellow", "a\\b"):
            with self.assertRaises(ValueError, msg=bad):
                R.parse_houses(bad)

    def test_empty_and_repeated_lists_are_refused(self):
        with self.assertRaises(ValueError):
            R.parse_houses("")
        with self.assertRaises(ValueError):
            R.parse_houses("house_sw,house_sw")


class Turn(unittest.TestCase):
    def test_long_wall_front_matches_the_registers_first_edge_for_house_yellow(self):
        # town_edge_plan: house_yellow quad edge a->b runs at -24.1 deg, facing_deg -114.1: the first edge is the front wall's direction
        self.assertAlmostEqual(R.model_turn(-114.1, "long"), -24.1, places=6)

    def test_end_wall_front_turns_a_further_90_degrees(self):
        self.assertAlmostEqual(R.model_turn(-105.7, "end") - R.model_turn(-105.7, "long"), 90.0, places=6)

    def test_the_turned_front_normal_points_along_facing(self):
        for facing in (-114.1, -105.7, -97.7):
            n_long = math.radians(-90.0 + R.model_turn(facing, "long"))     # long wall normal is -y
            n_end = math.radians(180.0 + R.model_turn(facing, "end"))       # west end wall normal is -x
            for n in (n_long, n_end):
                self.assertAlmostEqual(math.cos(n), math.cos(math.radians(facing)), places=6)
                self.assertAlmostEqual(math.sin(n), math.sin(math.radians(facing)), places=6)

    def test_unknown_front_is_refused(self):
        with self.assertRaises(ValueError):
            R.model_turn(0.0, "back")


class Specs(unittest.TestCase):
    def test_every_house_spec_loads_with_all_four_sheets(self):
        for f in sorted(os.listdir(SPECS)):
            spec = R.load_spec(SPECS, f[:-5])
            self.assertIn(spec["front"], ("long", "end"))
            self.assertLess(spec["eave"], spec["ridge"])

    def test_a_spec_missing_a_sheet_is_refused(self):
        import json
        import tempfile
        d = tempfile.mkdtemp()
        with open(os.path.join(SPECS, "house_yellow.json"), encoding="utf-8") as f:
            spec = json.load(f)
        del spec["gain"]["roof"]
        with open(os.path.join(d, "h.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f)
        with self.assertRaises(ValueError):
            R.load_spec(d, "h")


if __name__ == "__main__":
    unittest.main()
