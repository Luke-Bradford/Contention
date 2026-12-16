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


class Attach(unittest.TestCase):
    """#907: a wreck record's attach_m points become sockets Fire, Smoke, Hatch_0..N."""
    WRECK = {"name": "SM_x_burnt", "size": [4.0, 9.4, 2.6], "slots": ["BurntSteel"],
             "bounds": [[-2.0, -5.6, 0.0], [2.0, 3.8, 2.6]]}

    def test_points_become_sockets_in_unreal_axes(self):
        rec = R.check_record(dict(self.WRECK, attach_m={"fire": [0.0, -0.9, 2.3], "smoke": [-0.1, 0.9, 2.4],
                                                        "hatches": [[-0.5, -1.2, 2.3], [0.4, 0.9, 2.4]]}))
        got = R.attach_sockets_cm(rec)
        self.assertEqual([n for n, _ in got], ["Fire", "Smoke", "Hatch_0", "Hatch_1"])
        for (_, g), w in zip(got, [(0.0, 90.0, 230.0), (-10.0, -90.0, 240.0), (-50.0, 120.0, 230.0), (40.0, -90.0, 240.0)]):
            for a, b in zip(g, w):
                self.assertAlmostEqual(a, b, places=6)

    def test_every_socket_made_is_one_the_importer_clears(self):
        # The importer removes old sockets by these names (the mesh's list cannot be read from Python, #968): a socket it makes but
        # does not know would survive a re-import with a stale position.
        rec = R.check_record(dict(self.WRECK, attach_m={"fire": [0, 0, 1], "smoke": [0, 0, 1], "hatches": [[0, 0, 1]] * R.MAX_HATCHES}))
        made = [n for n, _ in R.attach_sockets_cm(rec)]
        self.assertEqual(len(made), 2 + R.MAX_HATCHES)
        self.assertEqual(set(made), set(R.ATTACH_SOCKET_NAMES))

    def test_no_attach_no_sockets(self):
        self.assertEqual(R.attach_sockets_cm(R.check_record(dict(self.WRECK))), [])
        self.assertEqual(R.attach_sockets_cm(R.check_record(dict(self.WRECK, attach_m={"fire": [0, 0, 1]}))), [("Fire", (0.0, -0.0, 100.0))])

    def test_bad_attach_is_refused(self):
        bad = [[], {}, {"flame": [0, 0, 1]}, {"fire": [0, 0]}, {"fire": [0, 0, "1"]}, {"fire": [0, 0, True]},
               {"fire": [0, 0, float("nan")]}, {"hatches": []}, {"hatches": [[0, 0, 1]] * (R.MAX_HATCHES + 1)},
               {"hatches": [0, 0, 1]}]
        for a in bad:
            with self.assertRaises(R.HandoffError, msg=str(a)):
                R.check_record(dict(self.WRECK, attach_m=a))

    def test_a_point_outside_the_model_is_refused_on_every_side(self):
        # Inside the slack on each face passes; just past it fails: the whole bounds box, not only its centre: each limit gets its own test (docs/review-lessons.md, item 7).
        lo, hi, s = [-2.0, -5.6, 0.0], [2.0, 3.8, 2.6], R.ATTACH_SLACK_M
        for axis in range(3):
            for edge, step in ((lo[axis], -1), (hi[axis], 1)):
                p = [0.0, 0.0, 1.0]
                p[axis] = edge + step * (s - 0.01)
                R.check_record(dict(self.WRECK, attach_m={"fire": list(p)}))
                p[axis] = edge + step * (s + 0.01)
                with self.assertRaises(R.HandoffError, msg=str(p)):
                    R.check_record(dict(self.WRECK, attach_m={"fire": list(p)}))

    def test_size_only_record_checks_the_box_about_the_pivot(self):
        rec = {"name": "SM_y", "size": [4.0, 8.0, 2.0], "slots": ["A"]}
        R.check_record(dict(rec, attach_m={"smoke": [1.9, -3.9, 2.0]}))
        with self.assertRaises(R.HandoffError):
            R.check_record(dict(rec, attach_m={"smoke": [0.0, 0.0, 3.0]}))

    def test_codex_records_pass(self):
        # Every wreck record Codex delivered with attach_m passes, when the hand-off folder is present (it is not in git).
        folder = os.environ.get("CONTENTION_COMBAT_VEHICLES", "")
        if not folder or not os.path.isdir(folder):
            self.skipTest("set CONTENTION_COMBAT_VEHICLES to Codex's Import/Vehicles folder")
        n = 0
        for f in sorted(os.listdir(folder)):
            if f.endswith(".json"):
                rec = R.read_record(os.path.join(folder, f))
                n += bool(R.attach_sockets_cm(rec))
        self.assertGreater(n, 0)


if __name__ == "__main__":
    unittest.main()
