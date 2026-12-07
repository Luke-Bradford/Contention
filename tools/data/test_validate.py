"""Tests for tools/data/validate.py. Run: python -m unittest discover -s tools/data -v"""
import sys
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


class RepositoryData(unittest.TestCase):
    def test_repository_data_validates(self):
        self.assertEqual(validate.main(), 0)


if __name__ == "__main__":
    unittest.main()
