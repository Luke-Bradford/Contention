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

    def test_camera_file_is_the_plans_camera(self):
        c = PLAN["camera"]
        self.assertEqual(CAMERA["eye_sim_m"], [c["x"], c["y"]])
        self.assertEqual(CAMERA["eye_z_m"], c["z"])
        self.assertEqual(CAMERA["pitch_deg"], -c["pitch_down"])
        self.assertEqual(CAMERA["yaw_deg"], -90 - c["yaw_toward_minus_x"])
        self.assertEqual(CAMERA["fov_h_deg"], c["hfov"])

    def test_deferred_objects_are_listed_not_built(self):
        self.assertIn("avenue_poles", PLAN["deferred"])
        self.assertNotIn("avenue_poles", {o["id"] for o in PLAN["objects"]})


if __name__ == "__main__":
    unittest.main()
