"""Tests for street_plume_plan.py (plain Python): python tools/unreal/test_street_plume_plan.py"""
import copy
import math
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_plume_plan as plan  # noqa: E402

HEADER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Source", "Contention", "Public",
                      "ContentionSmokePlume.h")


def one(**changes):
    """The main plume with some properties changed (None removes one)."""
    label, x, y, props = copy.deepcopy(plan.PLUMES[0])
    for k, v in changes.items():
        if v is None:
            props.pop(k)
        else:
            props[k] = v
    return [(label, x, y, props)]


class PlumePlanTests(unittest.TestCase):
    def test_the_plan_is_valid_and_has_one_plume_and_two_smoulders(self):
        self.assertEqual(plan.problems(), [])
        self.assertEqual([p[0] for p in plan.PLUMES], ["Plume_main", "Plume_car", "Plume_corner"])
        heights = [p[3]["height_m"] for p in plan.PLUMES]
        self.assertTrue(40.0 <= heights[0] <= 80.0, "the plume is 40-80 m tall (#605)")
        self.assertTrue(all(h < 20.0 for h in heights[1:]), "the smoulders are small")

    def test_the_main_plume_is_a_thin_broken_ribbon_far_down_the_street(self):
        # #606: the concept's plume is thin and ragged, behind the far block (y 168) toward the horizon, not a column
        # behind the near block (y 78).
        _label, _x, y, props = plan.PLUMES[0]
        self.assertGreater(y, 200.0)
        self.assertLessEqual(props["base_radius_m"], 2.0)
        self.assertLessEqual(props["top_radius_m"], 8.0)
        self.assertGreaterEqual(props["raggedness"], 0.5)
        self.assertTrue(all("raggedness" not in p[3] for p in plan.PLUMES[1:]), "the smoulders stay as they were")

    def test_property_names_are_the_actors(self):
        # Each plan property is a UPROPERTY of the header (CamelCase of the snake_case name), and the header's are all known.
        with open(HEADER, encoding="utf-8") as f:
            declared = set(re.findall(r"^\t(?:float|int32|FLinearColor) (\w+)\s*=", f.read(), re.M))
        camel = {"".join(w.capitalize() for w in name.split("_")) for name in plan.PROPS}
        wanted = {"HeightM", "DriftM", "WindYawDeg", "BaseRadiusM", "TopRadiusM", "LifeS", "PuffCount", "Opacity", "Raggedness", "Seed"}
        self.assertEqual(camel, wanted)
        self.assertTrue(wanted <= declared, f"missing in the header: {wanted - declared}")

    def test_an_unknown_property_is_rejected(self):
        plumes = one()
        plumes[0][3]["hieght_m"] = 5.0
        self.assertTrue(any("unknown property 'hieght_m'" in p for p in plan.problems(plumes)))

    def test_every_required_property_is_required(self):
        for key in plan.REQUIRED:
            with self.subTest(key=key):
                self.assertTrue(any(f"no {key}" in p for p in plan.problems(one(**{key: None}))))

    def test_limits_each_have_a_failing_case(self):
        cases = (("height_m", 0.0, "must be positive"), ("life_s", -1.0, "must be positive"),
                 ("base_radius_m", 0.0, "must be positive"), ("top_radius_m", -2.0, "must be positive"),
                 ("puff_count", 0, "puff_count must be 1 to"), ("puff_count", plan.MAX_PUFFS + 1, "puff_count must be 1 to"),
                 ("opacity", 1.5, "opacity must be 0 to 1"), ("opacity", -0.1, "opacity must be 0 to 1"),
                 ("raggedness", 1.1, "raggedness must be 0 to 1"), ("raggedness", -0.1, "raggedness must be 0 to 1"),
                 ("drift_m", math.nan, "not a finite number"), ("wind_yaw_deg", math.inf, "not a finite number"))
        for key, value, text in cases:
            with self.subTest(key=key, value=value):
                self.assertTrue(any(text in p for p in plan.problems(one(**{key: value}))), plan.problems(one(**{key: value})))

    def test_limits_hold_at_their_edges(self):
        for changes in ({"puff_count": 1}, {"puff_count": plan.MAX_PUFFS}, {"opacity": 0.0}, {"opacity": 1.0}):
            with self.subTest(changes=changes):
                self.assertEqual(plan.problems(one(**changes)), [])

    def test_position_and_duplicate_labels(self):
        label, x, y, props = plan.PLUMES[0]
        self.assertTrue(plan.problems([(label, plan.STREET_HALF_M + 1, y, props)]))
        self.assertTrue(plan.problems([(label, x, math.nan, props)]))
        self.assertTrue(any("placed twice" in p for p in plan.problems([plan.PLUMES[0], plan.PLUMES[0]])))


if __name__ == "__main__":
    unittest.main()
