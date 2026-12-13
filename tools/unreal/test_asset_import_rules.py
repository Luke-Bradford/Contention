"""Tests of the shared importer's record rules (#758). Run: python -m unittest tools/unreal/test_asset_import_rules.py"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_import_rules as R  # noqa: E402

REC = {"name": "SM_OpeningTest", "units": "metres", "front": "-Y", "size": [7.4, 0.35, 7.5], "slots": ["Base", "Stone", "Pane"]}
MIN, MAX = (-370.0, -21.0, 0.0), (370.0, 14.0, 750.0)       # as imported on 2026-12-12


class Record(unittest.TestCase):
    def test_a_good_record_passes(self):
        self.assertIs(R.check_record(REC), REC)

    def test_missing_keys_and_bad_values_are_refused(self):
        bad = [{k: v for k, v in REC.items() if k != "slots"}, dict(REC, name="../x"), dict(REC, name=""), dict(REC, units="cm"), dict(REC, front="+X"),
               dict(REC, size=[1, 2]), dict(REC, size=[1, 2, float("nan")]), dict(REC, size=[1, 0, 1]), dict(REC, size=[1, True, 1]),
               dict(REC, slots=[]), dict(REC, slots=["A", "A"]), dict(REC, slots=["A", ""]), dict(REC, bounds_min_m=[0, 0, 0]), []]
        for rec in bad:
            with self.assertRaises(R.HandoffError, msg=str(rec)):
                R.check_record(rec)

    def test_a_file_that_is_not_json_is_refused_by_name(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            with open(p, "w") as f:
                f.write("{")
            with self.assertRaises(R.HandoffError) as e:
                R.read_record(p)
            self.assertIn("r.json", str(e.exception))
            with open(p, "w") as f:
                json.dump(REC, f)
            self.assertEqual(R.read_record(p)["name"], "SM_OpeningTest")

    def test_the_pair_form_of_bounds_is_the_same_as_the_two_keys(self):
        rec = R.check_record(dict(REC, bounds=[[-3.7, -0.14, 0.0], [3.7, 0.21, 7.5]]))
        self.assertEqual(rec["bounds_min_m"], [-3.7, -0.14, 0.0])
        self.assertEqual(R.check_record(rec), rec)      # checking a checked record changes nothing (the importer checks what read_record returned)
        self.assertEqual(R.problems(rec, MIN, MAX, REC["slots"]), [])
        for bad in (dict(REC, bounds=[[0, 0, 0]]), dict(REC, bounds=[[0, 0, 0], [1, 1]]), dict(REC, bounds=[[0, 0, 0], [1, 1, 1]], bounds_min_m=[0, 0, 0])):
            with self.assertRaises(R.HandoffError):
                R.check_record(bad)


class Match(unittest.TestCase):
    def test_the_imported_test_mesh_matches_its_record(self):
        self.assertEqual(R.problems(REC, MIN, MAX, ["Base", "Stone", "Pane"]), [])

    def test_within_a_centimetre_passes_and_beyond_fails(self):
        self.assertEqual(R.problems(REC, MIN, (370.9, 14.0, 750.0), REC["slots"]), [])
        self.assertTrue(R.problems(REC, MIN, (371.2, 14.0, 750.0), REC["slots"]))

    def test_a_hundredth_scale_import_is_named(self):
        out = R.problems(REC, (-3.7, -0.21, 0.0), (3.7, 0.14, 7.5), REC["slots"])
        self.assertEqual(len(out), 1)
        self.assertIn("SM_OpeningTest", out[0])
        self.assertIn("units or scale", out[0])

    def test_slot_order_matters(self):
        out = R.problems(REC, MIN, MAX, ["Pane", "Stone", "Base"])
        self.assertEqual(len(out), 1)
        self.assertIn("slots", out[0])

    def test_bounds_catch_a_moved_pivot_that_size_alone_misses(self):
        rec = dict(REC, bounds_min_m=[-3.7, -0.14, 0.0], bounds_max_m=[3.7, 0.21, 7.5])
        lo, hi = R.expected_bounds_cm(rec)
        for got, want in zip(lo + hi, (-370.0, -21.0, 0.0, 370.0, 14.0, 750.0)):
            self.assertAlmostEqual(got, want, places=6)
        self.assertEqual(R.problems(rec, MIN, MAX, REC["slots"]), [])
        moved = R.problems(rec, (-270.0, -21.0, 0.0), (470.0, 14.0, 750.0), REC["slots"])
        self.assertEqual(len(moved), 1)
        self.assertIn("pivot", moved[0])
        self.assertIsNone(R.expected_bounds_cm(REC))

    def test_footprint_becomes_two_sockets_centred_on_the_pivot(self):
        self.assertIsNone(R.footprint_sockets_cm(REC))
        rec = R.check_record(dict(REC, footprint_m=[21, 12]))
        self.assertEqual(R.footprint_sockets_cm(rec), ((-1050.0, -600.0, 0.0), (1050.0, 600.0, 0.0)))

    def test_a_bad_footprint_is_refused(self):
        for fp in ([21], [21, 0], [21, -1], [21, "x"], [21, True], [21, float("inf")], "21x12"):
            with self.assertRaises(R.HandoffError, msg=str(fp)):
                R.check_record(dict(REC, footprint_m=fp))


if __name__ == "__main__":
    unittest.main()
