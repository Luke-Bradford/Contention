"""Tests of the TownEdge plan (#719). Run: python -m unittest tools/unreal/test_town_edge_plan.py

The plan (town_edge_plan.json) is written by town_edge_register.py from the hand-read register and the match camera; the scene is built from it
only. These tests keep the file usable by the three things that read it: the scene builder (setup_town_edge.py), the engine's id capture and
tools/art/match_report.py."""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "art"))
import match_report  # noqa: E402
sys.path.insert(0, HERE)
from town_edge_tables import AVENUE_MATERIALS, GROUND_MATERIALS, LIGHT, PALETTES, SUN, check_plan_keys  # noqa: E402

PLAN = json.load(open(os.path.join(HERE, "town_edge_plan.json"), encoding="utf-8"))
CAMERA = json.load(open(os.path.join(HERE, "town_edge_camera.json"), encoding="utf-8"))
KINDS = {"building", "shop", "spire", "stack", "tree", "person", "vehicle", "avenue_part", "rail", "mass", "canopy_group", "ground"}
NEEDS = {
    "building": ("quad_world", "eave", "ridge", "roof", "wall_srgb", "roof_srgb"),
    "shop": ("front", "depth", "height", "wall_srgb", "roof_srgb"),
    "spire": ("tower", "height", "roof_srgb"),
    "stack": ("base_world", "height", "diameter", "srgb"),
    "tree": ("base_world", "crown_srgb", "crown_px"),
    "person": ("base_world", "srgb"),
    "vehicle": ("base_world", "vehicle", "facing", "srgb"),
    "avenue_part": ("world", "material", "srgb"),
    "rail": ("world", "centre", "srgb"),
    "mass": ("world", "mass", "height", "srgb"),
    "canopy_group": ("world", "srgb"),
    "ground": ("world", "material", "srgb"),
}


class Plan(unittest.TestCase):
    def test_register_is_valid_for_the_match_report(self):
        objects = match_report.check_register(PLAN)       # id, class, tier, outline of every object; ids unique; at most 215
        self.assertGreater(len(objects), 100)

    def test_every_object_has_what_its_builder_reads(self):
        ids = set()
        for o in PLAN["objects"]:
            self.assertIn(o["kind"], KINDS, o["id"])
            for key in NEEDS[o["kind"]]:
                self.assertIn(key, o, f"{o['id']} lacks {key}")
            self.assertNotIn(o["id"], ids)
            ids.add(o["id"])
        spire = next(o for o in PLAN["objects"] if o["kind"] == "spire")
        self.assertIn(spire["tower"], ids)

    def test_outlines_lie_in_the_frame_of_the_target(self):
        w, h = PLAN["frame"]
        for o in PLAN["objects"]:
            for x, y in o["outline"]:
                self.assertTrue(-60 <= x <= w + 60 and -60 <= y <= h + 60, f"{o['id']} outline point ({x}, {y}) is more than 60 px outside the {w} x {h} frame")

    def test_depth_tiers_follow_the_distance(self):
        for o in PLAN["objects"]:
            expected = "near" if o["distance_m"] < 100 else ("mid" if o["distance_m"] < 400 else "far")
            self.assertEqual(o["tier"], expected, o["id"])

    def test_building_heights_and_sizes_are_plausible(self):
        for o in PLAN["objects"]:
            if o["kind"] == "building" and o["id"] not in ("church_tower",):
                self.assertTrue(o["ridge"] >= o["eave"] > 1.0, o["id"])
                self.assertTrue(all(1.5 <= s <= 150.0 for s in o["size_m"]), f"{o['id']} footprint {o['size_m']}")

    def test_height_fit_is_recorded_and_bounded(self):
        """fit_height (register writer) moves a building's ridge or flat eave to the row of its registered top, by at most 45%, and says so."""
        fitted = [o for o in PLAN["objects"] if "height_fit" in o]
        self.assertGreater(len(fitted), 15)
        for o in fitted:
            e0, (e1, r1) = o["height_fit"]["from"][0], o["height_fit"]["to"]
            if o["roof"] == "flat":
                self.assertLessEqual(abs(e1 - e0), 0.45 * e0 + 1e-6, o["id"])
            else:
                self.assertEqual(e1, e0, o["id"])           # a pitched roof keeps its eave
                if o["id"] == "church_nave":
                    continue
                span = min(o["size_m"])
                cap = 0.6 * span if o["storeys"] >= 2 else 0.225 * span      # houses rise at most 0.6 of the span, halls and sheds 0.225
                self.assertLessEqual(r1 - e1, cap + 0.05, o["id"])

    def test_stack_height_and_conifers_come_from_the_register(self):
        stack = next(o for o in PLAN["objects"] if o["kind"] == "stack")
        self.assertGreater(stack["height"], 10.0)
        self.assertGreater(stack["diameter"], 0.8)
        self.assertEqual(sum(1 for o in PLAN["objects"] if o.get("tone") == "conifer"), 2)

    def test_people_boxes_are_as_wide_as_people(self):
        for o in PLAN["objects"]:
            if o["kind"] == "person":
                xs = [p[0] for p in o["outline"]]
                self.assertEqual(max(xs) - min(xs), 6, o["id"])

    def test_register_has_no_field_band_over_the_far_blocks(self):
        """The independent reading (729) found nothing at the top left that is a field: the far slabs fill it."""
        self.assertNotIn("fields_far_l", {o["id"] for o in PLAN["objects"]})

    def test_every_material_and_tone_has_a_flat_colour(self):
        """The builder (setup_town_edge.check_materials) refuses a plan with a material or tone it cannot colour; the plan must not have one."""
        for o in PLAN["objects"]:
            if o["kind"] == "ground":
                self.assertIn(o["material"], GROUND_MATERIALS, o["id"])
            elif o["kind"] == "avenue_part":
                self.assertIn(o["material"], AVENUE_MATERIALS, o["id"])
            elif o["kind"] == "canopy_group":
                self.assertIn(o.get("tone"), PALETTES, o["id"])

    def test_camera_file_is_the_plans_camera(self):
        c = PLAN["camera"]
        self.assertEqual(CAMERA["eye_sim_m"], [c["x"], c["y"]])
        self.assertEqual(CAMERA["eye_z_m"], c["z"])
        self.assertEqual(CAMERA["pitch_deg"], -c["pitch_down"])
        self.assertEqual(CAMERA["yaw_deg"], -90 - c["yaw_toward_minus_x"])
        self.assertEqual(CAMERA["fov_h_deg"], c["hfov"])

    def test_deferred_objects_are_listed_not_registered(self):
        """What the scene does not build yet is listed in the plan; none of it is a register object (the match report scores the register)."""
        self.assertTrue(PLAN["deferred"])
        self.assertFalse(set(PLAN["deferred"]) & {o["id"] for o in PLAN["objects"]})


class PlanKeys(unittest.TestCase):
    """check_plan_keys: the plan load fails with the object's id when a required key is missing (review of #734)."""

    def test_the_plan_passes(self):
        check_plan_keys(PLAN["objects"])

    def test_a_building_without_quad_world_is_named(self):
        bad = [dict(o) for o in PLAN["objects"] if o["kind"] == "building"][:1]
        del bad[0]["quad_world"]
        with self.assertRaisesRegex(ValueError, bad[0]["id"] + r".*quad_world"):
            check_plan_keys(bad)

    def test_a_missing_or_unknown_tier_fails(self):
        o = dict(PLAN["objects"][0])
        del o["tier"]
        with self.assertRaisesRegex(ValueError, "tier"):
            check_plan_keys([o])
        o["tier"] = "middle"
        with self.assertRaisesRegex(ValueError, "middle"):
            check_plan_keys([o])


class TestFiles(unittest.TestCase):
    def test_no_test_class_follows_the_main_guard(self):
        """A TestCase defined after `if __name__ == "__main__"` is not collected by `python -m unittest` (review of #734)."""
        import glob
        import re
        for path in glob.glob(os.path.join(HERE, "test_town_edge_*.py")):
            text = open(path, encoding="utf-8").read()
            m = re.search(r'^if __name__ == "__main__":', text, re.M)
            if m:
                self.assertIsNone(re.search(r"^(class\s|def test_)", text[m.end():], re.M), path)



class LightDefaults(unittest.TestCase):
    """The capture scripts repeat the rig as parameter defaults; they must match the table the level builder reads (review of #735)."""

    def test_the_capture_scripts_use_the_tables_numbers(self):
        import re
        for name in ("run_town_edge.ps1", "run_town_edge_frametime.ps1"):
            text = open(os.path.join(HERE, name), encoding="utf-8").read()
            if name == "run_town_edge.ps1":
                for key, want in (("Sun", SUN["lux"]), ("Ev100", LIGHT["ev"]), ("Angle", LIGHT["angle"]), ("Sky", LIGHT["sky"])):
                    m = re.search(r"\[double\]\$" + key + r" = ([0-9.]+)", text)
                    self.assertIsNotNone(m, (name, key))
                    self.assertEqual(float(m.group(1)), want, (name, key))
            else:
                for key, want in (("sun", SUN["lux"]), ("ev", LIGHT["ev"]), ("angle", LIGHT["angle"]), ("sky", LIGHT["sky"])):
                    m = re.search(r"\b" + key + r"=([0-9.]+)", text)
                    self.assertIsNotNone(m, (name, key))
                    self.assertEqual(float(m.group(1)), want, (name, key))

    def test_the_two_scripts_share_pitch_and_the_fog_and_tint_keys(self):
        """The frametime script's rig line is the capture script's: the same pitch and the same RigExtra keys (fog, tint, fog colour, aerial)."""
        import re
        cap = open(os.path.join(HERE, "run_town_edge.ps1"), encoding="utf-8").read()
        ft = open(os.path.join(HERE, "run_town_edge_frametime.ps1"), encoding="utf-8").read()
        extra = re.search(r'\[string\]\$RigExtra = "([^"]+)"', cap).group(1)
        self.assertIn(extra, ft)
        self.assertIn("pitch=" + str(int(SUN["pitch"])), ft)
        self.assertEqual(float(re.search(r"\[double\]\$SunPitch = (-?[0-9.]+)", cap).group(1)), SUN["pitch"])


if __name__ == "__main__":
    unittest.main()
