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

    def test_emptying_counts_what_it_removes_by_class(self):
        kept, removed = level_rules.emptying(["WorldSettings", "Brush", "PostProcessVolume", "StaticMeshActor",
                                              "PostProcessVolume", "SkyLight"])
        self.assertEqual(kept, ["WorldSettings", "Brush"])
        self.assertEqual(removed, {"PostProcessVolume": 2, "StaticMeshActor": 1, "SkyLight": 1})
        self.assertEqual(level_rules.removed_text(removed), "2 PostProcessVolume, 1 SkyLight, 1 StaticMeshActor")
        self.assertEqual(level_rules.removed_text({}), "nothing")

    def test_a_level_may_hold_one_post_process_volume_and_no_more(self):
        self.assertIsNone(level_rules.volume_problem("/Game/Maps/Street", 0))
        self.assertIsNone(level_rules.volume_problem("/Game/Maps/Street", 1))
        for count in (2, 59):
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
