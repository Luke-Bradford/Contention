"""Tests for ltv_doors_table.py (#907).

  python -m unittest discover -s tools/unreal -v
"""
import copy
import os
import unittest

import ltv_doors_table as ldt

SHA = "c" * 64
IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
TRI = [[-100.0, -4.0, -11.0], [0.0, -4.0, -11.0], [0.0, 0.0, 40.0]]


def doc():
    mounts, files = {}, {}
    for unit in ldt.UNITS:
        for pose in ldt.POSES:
            mounts[f"{unit}_{pose}"] = {"turret_cm": [-24.0, 0.0, 234.0], "rotation": copy.deepcopy(IDENTITY),
                                        "pins_cm": {k: [72.8, 104.8 if k.startswith("neg") else -104.8, 126.0]
                                                    for k in ldt.KEYS}}
        for key in ldt.KEYS:
            for shape in ldt.SHAPES:
                faces = {"plate": [TRI, TRI]}
                if shape == "whole":
                    faces["glass"] = [TRI, TRI]
                for lod in range(3):
                    files[f"{unit}_{key}_{shape}_lod{lod}.fbx"] = {"triangles": 1} if lod else {"triangles": 1,
                                                                                               "faces_cm": faces}
    return {"mounts": mounts, "files": files}


class Poses(unittest.TestCase):
    def test_order_and_values(self):
        got = ldt.poses(doc())
        self.assertEqual([(u, p) for u, p, _, _ in got], [("adc_ltv", 0), ("adc_ltv", 1), ("edp_ltv", 0), ("edp_ltv", 1)])
        self.assertEqual(got[0][2][0], (72.8, 104.8, 126.0))
        self.assertEqual(got[0][2][2], (72.8, -104.8, 126.0))   # pos_front: the vehicle's left, -Y

    def test_rejects_bad_mounts(self):
        def broken(change):
            d = doc()
            change(d["mounts"]["edp_ltv_damaged"])
            return d
        cases = {
            "missing pin": broken(lambda m: m["pins_cm"].pop("pos_rear")),
            "nan pin": broken(lambda m: m["pins_cm"].__setitem__("neg_rear", [0.0, float("nan"), 0.0])),
            "far pin": broken(lambda m: m["pins_cm"].__setitem__("neg_rear", [0.0, 2000.0, 0.0])),
            "scaled": broken(lambda m: m.__setitem__("rotation", [[2.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])),
            "mirror": broken(lambda m: m.__setitem__("rotation", [[1.0, 0, 0], [0, -1.0, 0], [0, 0, 1.0]])),
            "two rows": broken(lambda m: m.__setitem__("rotation", IDENTITY[:2])),
        }
        for name, d in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                ldt.poses(d)
        with self.assertRaises(ValueError):
            ldt.poses({"files": {}})


class Faces(unittest.TestCase):
    def test_count_and_order(self):
        got = ldt.faces(doc())
        # per unit and key: whole 2 plate + 2 glass, broken 2 plate, bent 2 plate
        self.assertEqual(len(got), 2 * 4 * 8)
        self.assertEqual([(k, s, f) for u, k, s, f, _ in got[:8]],
                         [(0, 0, 0), (0, 0, 0), (0, 0, 1), (0, 0, 1), (0, 1, 0), (0, 1, 0), (0, 2, 0), (0, 2, 0)])

    def test_rejects_bad_faces(self):
        d = doc()
        d["files"]["adc_ltv_pos_rear_broken_lod0.fbx"]["faces_cm"]["glass"] = [TRI, TRI]   # a broken pane stops nothing
        with self.assertRaises(ValueError):
            ldt.faces(d)
        d = doc()
        d["files"]["edp_ltv_neg_front_whole_lod0.fbx"]["faces_cm"]["plate"] = [TRI]
        with self.assertRaises(ValueError):
            ldt.faces(d)
        d = doc()
        d["files"]["edp_ltv_neg_front_bent_lod0.fbx"]["faces_cm"]["plate"] = [TRI, [TRI[0], TRI[1]]]
        with self.assertRaises(ValueError):
            ldt.faces(d)
        d = doc()
        del d["files"]["adc_ltv_neg_rear_bent_lod0.fbx"]
        with self.assertRaises(ValueError):
            ldt.faces(d)


class Render(unittest.TestCase):
    def test_table(self):
        text = ldt.render(doc(), SHA)
        self.assertTrue(text.startswith(ldt.HEADER))
        self.assertIn(f'GLtvDoorsSha256 = TEXT("{SHA}")', text)
        self.assertIn('\t{TEXT("adc_ltv"), 0, {FVector(72.8000, 104.8000, 126.0000), ', text)
        self.assertIn("{FVector(1.000000, 0.000000, 0.000000), FVector(0.000000, 1.000000, 0.000000), "
                      "FVector(0.000000, 0.000000, 1.000000)}},", text)
        self.assertEqual(text.count('{TEXT("edp_ltv"), 3, 2, 0, '), 2)   # pos_rear bent plate: two triangles
        self.assertEqual(text.count("\t{TEXT("), 4 + 64)

    def test_committed_table_is_the_pinned_delivery(self):
        """The compiled-in table carries the pinned doors.json hash (its body is checked by --check against the pack)."""
        with open(ldt.OUT, encoding="utf-8") as f:
            text = f.read()
        self.assertTrue(text.startswith(ldt.HEADER + "\n" + ldt.SHA_LINE.format(ldt.DOORS_SHA256) + "\n"))
        self.assertEqual(text.count("\t{TEXT("), 4 + 64)

    def test_load_refuses_another_delivery(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with self.assertRaises((ValueError, OSError)):
            ldt.load(here)   # no doors.json here, or not the pinned one


if __name__ == "__main__":
    unittest.main()
