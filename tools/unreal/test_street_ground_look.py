"""Tests for the look constants of street_ground.py (#600: a wet, dark street). The module imports `unreal`, so it is
read as text and its literal tables are evaluated with `ast.literal_eval`: the numbers tested are the ones the
materials are built from, not a copy.

  python -m unittest discover -s tools/unreal -v
"""
import ast
import os
import unittest

import street_surface

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "street_ground.py")
ROAD_HALF = 4.5  # setup_street_map.ROAD_HALF; the road's check only needs it wide enough for both gutters


def table(name):
    with open(SOURCE, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found in street_ground.py")


def mean(rgb):
    return sum(rgb) / len(rgb)


class WetDarkStreet(unittest.TestCase):
    def test_road_keys_pass_the_water_check(self):
        street_surface.check_road_water(table("ROAD"), ROAD_HALF)

    def test_surfaces_are_dark(self):
        # The concept is after rain: asphalt, pavement and yard ground were all pale before #600 (0.55, 0.27, 0.43).
        self.assertLess(mean(table("ROAD")["tint"]), 0.40)
        self.assertLess(mean(table("PAVEMENT")["tint"]), 0.22)
        self.assertLess(mean(table("GROUND")["grass"]["tint"]), 0.34)
        self.assertLess(mean(table("GROUND")["mud"]["tint"]), 0.36)

    def test_wetness_is_everywhere_and_in_range(self):
        wet = table("GROUND")["wet"]
        self.assertTrue(0.2 <= wet["base"] <= 1.0)          # a yard is damp all over, not only at the kerb
        self.assertTrue(0.0 < wet["grass_rough"] < 1.0)     # wet grass is smoother than the dry 0.85 to 1.0
        self.assertLess(wet["dark"], 0.7)                   # and darker

    def test_pavement_slabs_are_smoother_when_wet(self):
        self.assertLessEqual(table("PAVEMENT")["rough"][0], 0.3)   # was 0.45
        self.assertLessEqual(table("PAVEMENT")["rough"][1], 0.85)  # was 1.0: dry slabs were fully matt

    def test_road_film_is_smooth(self):
        self.assertLessEqual(table("ROAD")["rough"][1], 0.6)   # the scan's roughest asphalt still shines (was 0.8)

    def test_yard_water_stays_rare(self):
        # A pool where the mean of two equalised fields passes t covers 2 * (1 - t)^2 of the ground at most: past
        # 6 % of the open yard the whole yard reads as a flood (seen at the 5 m camera while tuning).
        t = table("GROUND")["water"][0]
        self.assertLess(2.0 * (1.0 - t) ** 2, 0.06)

    def test_marks_keep_their_contrast_on_the_dark_base(self):
        self.assertGreaterEqual(table("MARKS")["foot"], 0.4)   # was 0.32 on a base twice as bright


if __name__ == "__main__":
    unittest.main()
