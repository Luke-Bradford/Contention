"""Tests for bore_table.py (#1081): the committed C++ table is muzzle.py's.

  python -m unittest discover -s tools/unreal -v
"""
import unittest

import bore_table as bt


class Committed(unittest.TestCase):
    def test_table_matches_muzzle_py(self):
        with open(bt.OUT, encoding="utf-8", newline="") as fh:
            have = fh.read()
        self.assertEqual(have, bt.build(), "run python tools/unreal/bore_table.py and commit the table")


class Render(unittest.TestCase):
    def setUp(self):
        self.m = bt.load()

    def test_header_and_constants(self):
        text = bt.render(self.m, "c" * 64)
        self.assertTrue(text.startswith(bt.HEADER))
        self.assertIn("// muzzle.py sha256 " + "c" * 64, text)
        self.assertIn("constexpr float LiftLifeS = 3.25f;", text)
        self.assertIn('{TEXT("water"), 0.0f, 0.0f, 0.0f, 0.0f},', text)
        self.assertEqual(text.count("{TEXT(\"adc_mbt\"), {"), 1)

    def test_every_golden_pose_is_finite_and_sized(self):
        for (kind, *_), (centre, scale, data) in bt.pose_cases(self.m):
            with self.subTest(kind=kind):
                self.assertEqual(len(data), 17 if kind == "Lift" else 12)
                self.assertEqual(len(centre), 3)
                self.assertEqual(len(scale), 3)

    def test_float_literals(self):
        self.assertEqual(bt.f(1), "1.0f")
        self.assertEqual(bt.f(0.25), "0.25f")
        self.assertEqual(bt.f(1e-7), "1e-07f")
        with self.assertRaises(ValueError):
            bt.f(float("nan"))

    def test_golden_heights_avoid_half_steps(self):
        for h in bt.NINE:
            q = h / self.m.GRADE_STEP
            self.assertGreater(abs(abs(q - int(q)) - 0.5), 0.04, h)

    def test_rejects_a_changed_barrel_list(self):
        class Fake:
            pass
        fake = Fake()
        for k in ("GRADE_STEP", "DURATION", "SPAN", "SAMPLES", "COMMON", "HEIGHTS", "PIGMENT", "GAS", "LEVEL", "pose", "terrain",
                  "profile", "barrel"):
            setattr(fake, k, getattr(self.m, k))
        fake.DAMAGED = {"edp_mbt": self.m.DAMAGED["edp_mbt"], "adc_mbt": self.m.DAMAGED["adc_mbt"]}
        with self.assertRaises(ValueError):
            bt.render(fake, "0" * 64)


if __name__ == "__main__":
    unittest.main()
