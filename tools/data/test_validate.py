"""Tests for tools/data/validate.py. Run: python -m unittest discover -s tools/data -v"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate  # noqa: E402


class RoleGaps(unittest.TestCase):
    def test_full_coverage_is_clean(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "a", "role": "mbt"}]
        self.assertEqual(validate.role_gaps(units, ["a"], ["rifle", "mbt"]), [])

    def test_missing_role_is_named_per_faction(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "b", "role": "mbt"}]
        self.assertEqual(validate.role_gaps(units, ["a", "b"], ["rifle", "mbt"]), [
            "units.csv: faction 'a' has no unit in core role 'mbt'",
            "units.csv: faction 'b' has no unit in core role 'rifle'",
        ])

    def test_role_of_another_faction_does_not_count(self):
        self.assertEqual(len(validate.role_gaps([{"faction": "b", "role": "uav"}], ["a"], ["uav"])), 1)

    def test_extra_roles_are_fine(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "a", "role": "ew"}]
        self.assertEqual(validate.role_gaps(units, ["a"], ["rifle"]), [])


class MissingKeys(unittest.TestCase):
    def test_lists_absent_values_in_enum_order(self):
        rows = [{"class": "road"}, {"class": "open"}]
        self.assertEqual(validate.missing_keys(rows, "class", ["open", "road", "water", "marsh"]), ["water", "marsh"])

    def test_complete_table_is_clean(self):
        self.assertEqual(validate.missing_keys([{"id": "foot"}], "id", ["foot"]), [])


class CombatRules(unittest.TestCase):
    """#82: cross-checks on data/combat_rules.json, on mutated copies of the real file."""

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.terrain = validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"]
        self.classes = validate.load_schema("units.schema.json")["properties"]["class"]["enum"]

    def check(self):
        return validate.combat_rules_errors(self.doc, self.terrain, self.classes)

    def test_repository_file_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_missing_terrain_class_fails(self):
        del self.doc["terrain"]["marsh"]
        self.assertIn("combat_rules.json: terrain has no entry for 'marsh'", self.check())

    def test_new_unit_class_without_rules_fails(self):
        self.classes = self.classes + ["tank"]
        self.assertIn("combat_rules.json: unit_classes has no entry for 'tank'", self.check())

    def test_unknown_class_in_rules_fails(self):
        self.doc["unit_classes"]["tank"] = dict(self.doc["unit_classes"]["infantry"])
        self.assertIn("combat_rules.json: unit_classes: 'tank' is not a known class", self.check())

    def test_pinned_exit_above_enter_fails(self):
        self.doc["suppression"]["states"]["pinned"]["exit"] = 70
        self.assertIn("combat_rules.json: suppression.states.pinned: exit must be below enter", self.check())

    def test_pinned_must_sit_above_suppressed(self):
        st = self.doc["suppression"]["states"]
        st["pinned"]["enter"] = st["suppressed"]["enter"]
        self.assertIn("combat_rules.json: suppression.states.pinned.enter must be above suppressed.enter", self.check())

    def test_broken_thresholds_must_be_ordered_under_cap(self):
        self.doc["suppression"]["broken"]["enter_mean"] = self.doc["suppression"]["cap"] + 1
        self.assertIn("combat_rules.json: suppression.broken needs exit_mean < enter_mean <= suppression.cap", self.check())

    def test_ground_class_needs_spotting(self):
        self.doc["unit_classes"]["infantry"]["spot_range_m"] = 0
        self.assertEqual(self.check(), ["combat_rules.json: unit_classes.infantry: ground classes need "
                                        "spot_range_m > 0 and signature > 0"])

    def test_air_class_may_have_no_spotting(self):
        air = [k for k, v in self.doc["unit_classes"].items() if v["air"]]
        if not air:
            self.skipTest("no air class in the data")
        self.doc["unit_classes"][air[0]]["spot_range_m"] = 0
        self.assertEqual(self.check(), [])

    def test_hedge_cover_outside_enum_fails_schema(self):
        from jsonschema import Draft202012Validator
        self.doc["features"]["hedge"]["cover"] = "medium"
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertTrue(list(Draft202012Validator(schema).iter_errors(self.doc)))
    def test_pinned_enter_above_cap_fails(self):
        s = self.doc["suppression"]
        s["states"]["pinned"]["enter"] = s["cap"] + 1
        self.assertIn("combat_rules.json: suppression.states.pinned.enter must not exceed suppression.cap",
                      self.check())

    def test_pinned_exit_must_sit_above_suppressed_exit(self):
        st = self.doc["suppression"]["states"]
        st["pinned"]["exit"] = st["suppressed"]["exit"]
        self.assertIn("combat_rules.json: suppression.states.pinned.exit must be above suppressed.exit",
                      self.check())


class LoadJson(unittest.TestCase):
    """A missing or malformed data file is reported, not a crash (#88 review)."""

    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            old, validate.DATA = validate.DATA, Path(d)
            try:
                path = Path(d) / "x.json"
                if text is not None:
                    path.write_text(text, encoding="utf-8")
                errors = []
                return validate.load_json(path, errors), errors
            finally:
                validate.DATA = old

    def test_missing_file_is_an_error(self):
        doc, errors = self.load(None)
        self.assertIsNone(doc)
        self.assertTrue(errors[0].startswith("x.json: cannot read"))

    def test_bad_syntax_names_the_line(self):
        doc, errors = self.load('{\n  "a": 1,\n}')
        self.assertIsNone(doc)
        self.assertTrue(errors[0].startswith("x.json: invalid JSON at line "))

    def test_top_level_must_be_an_object(self):
        self.assertEqual(self.load("[1, 2]")[1], ["x.json: top level must be an object"])

    def test_good_file_loads(self):
        self.assertEqual(self.load('{"a": 1}'), ({"a": 1}, []))


class RepositoryData(unittest.TestCase):
    def test_repository_data_validates(self):
        self.assertEqual(validate.main(), 0)


if __name__ == "__main__":
    unittest.main()
