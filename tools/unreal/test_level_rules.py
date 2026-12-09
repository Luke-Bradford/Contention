"""Tests for level_rules.py: what an emptied level keeps, the one-volume rule, and a look table's exposure.

  python -m unittest discover -s tools/unreal -v
"""
import unittest

import level_rules

AUTO = {"exposure_bias": -0.6, "exposure_min_ev": -4.0, "exposure_max_ev": 16.0}


class LevelRulesTest(unittest.TestCase):
    def test_an_emptied_level_keeps_only_world_settings_and_the_default_brush(self):
        self.assertTrue(level_rules.kept_when_emptied("WorldSettings"))
        self.assertTrue(level_rules.kept_when_emptied("Brush"))

    def test_a_post_process_volume_is_removed_though_it_is_a_brush_subclass(self):
        # The bug of #507: the test was isinstance(actor, Brush), and every volume passed it.
        for name in ("PostProcessVolume", "Volume", "NavMeshBoundsVolume", "LightmassImportanceVolume",
                     "StaticMeshActor", "DirectionalLight", "PlayerStart"):
            self.assertFalse(level_rules.kept_when_emptied(name), name)

    def test_what_an_emptying_removed_is_counted_by_class(self):
        removed = level_rules.count_by_class(n for n in ["PostProcessVolume", "StaticMeshActor", "PostProcessVolume",
                                                         "SkyLight"])
        self.assertEqual(removed, {"PostProcessVolume": 2, "StaticMeshActor": 1, "SkyLight": 1})
        self.assertEqual(level_rules.counts_text(removed), "2 PostProcessVolume, 1 SkyLight, 1 StaticMeshActor")
        self.assertEqual(level_rules.count_by_class([]), {})
        self.assertEqual(level_rules.counts_text({}), "nothing")

    def test_a_colour_keeps_red_first_and_blue_last(self):
        # The bug of #485: (r, g, b) handed over positionally landed as b, g, r.
        self.assertEqual(level_rules.colour_bytes((1.0, 0.5, 0.0)), {"r": 255, "g": 128, "b": 0})
        self.assertEqual(level_rules.colour_bytes([0.0, 0.0, 1.0]), {"r": 0, "g": 0, "b": 255})

    def test_the_rigs_sun_is_the_warm_colour_it_has_always_shown(self):
        # Before #485 the table read (0.92, 0.95, 1.0) and was applied with red and blue swapped, truncated:
        # r 255, g 242, b 234. The table now says that colour (blue is one step of 255 up, from rounding).
        self.assertEqual(level_rules.colour_bytes((1.0, 0.95, 0.92)), {"r": 255, "g": 242, "b": 235})

    def test_a_colour_must_be_three_numbers_in_range(self):
        for bad in ((1.0, 0.5), (1.0, 0.5, 0.2, 1.0), (1.2, 0.5, 0.5), (-0.1, 0.5, 0.5), ("1", 0.5, 0.5),
                    (True, 0.5, 0.5), (float("nan"), 0.5, 0.5)):
            with self.assertRaises(ValueError, msg=repr(bad)):
                level_rules.colour_bytes(bad)

    def test_a_level_holds_exactly_one_post_process_volume(self):
        self.assertIsNone(level_rules.volume_problem("/Game/Maps/Street", 1))
        # None: the look table reached nothing (#517). Two or more: they blend (#507; Battle held 16, Street 59).
        for count in (0, 2, 16, 59):
            problem = level_rules.volume_problem("/Game/Maps/Street", count)
            self.assertIn(f"holds {count} post-process volumes", problem)
            self.assertIn("/Game/Maps/Street", problem)

    def test_a_look_without_exposure_fixed_meters_with_its_bias_and_limits(self):
        self.assertEqual(level_rules.exposure(AUTO),
                         {"method": "histogram", "bias": -0.6, "min_ev": -4.0, "max_ev": 16.0})

    def test_exposure_fixed_wins_and_the_auto_keys_cannot_reach_the_volume(self):
        got = level_rules.exposure({**AUTO, "exposure_fixed": -1.8})
        self.assertEqual(got, {"method": "manual", "bias": -1.8})   # no min_ev, no max_ev, not the bias of -0.6
        # The order of the keys in the table does not matter.
        self.assertEqual(level_rules.exposure({"exposure_fixed": -1.8, **AUTO}), got)
        self.assertEqual(level_rules.exposure({"exposure_fixed": 0})["bias"], 0.0)


if __name__ == "__main__":
    unittest.main()
