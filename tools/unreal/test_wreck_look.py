"""Tests of wreck_look.py (#633). Run: python -m unittest tools/unreal/test_wreck_look.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wreck_look  # noqa: E402


class ParseValue(unittest.TestCase):
    def test_default(self):
        self.assertEqual(wreck_look.parse_value(None), wreck_look.WRECK_VALUE)
        self.assertEqual(wreck_look.parse_value(" "), wreck_look.WRECK_VALUE)
        self.assertTrue(wreck_look.MIN_VALUE <= wreck_look.WRECK_VALUE < 1.0)

    def test_value(self):
        self.assertEqual(wreck_look.parse_value("0.4"), 0.4)

    def test_rejects(self):
        for bad in ("0", "1.5", "nan", "inf", "-1", "dark"):
            with self.assertRaises(ValueError, msg=bad):
                wreck_look.parse_value(bad)


if __name__ == "__main__":
    unittest.main()
