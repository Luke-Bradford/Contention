"""Tests of buffer_pngs.py (#725). Run: python -m unittest tools/unreal/test_buffer_pngs.py"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buffer_pngs  # noqa: E402


def planes(r, g, b):
    return {c: np.full((2, 3), v, np.float32) for c, v in zip("RGB", (r, g, b))}


class Convert(unittest.TestCase):
    def test_base_colour_is_srgb_encoded(self):
        out = buffer_pngs.convert(planes(0.18, 0.0, 1.0), "base")
        self.assertEqual(out.shape, (2, 3, 3))
        self.assertEqual(tuple(out[0, 0]), (118, 0, 255))      # linear 0.18 is sRGB 118

    def test_roughness_is_grey_from_the_first_channel(self):
        out = buffer_pngs.convert(planes(0.5, 0.0, 0.0), "roughness")
        self.assertEqual(tuple(out[1, 2]), (128, 128, 128))

    def test_normal_maps_minus_one_to_one(self):
        out = buffer_pngs.convert(planes(-1.0, 0.0, 1.0), "normal")
        self.assertEqual(tuple(out[0, 0]), (0, 128, 255))
        unsigned = buffer_pngs.convert(planes(0.0, 0.5, 1.0), "normal")     # already 0..1: left as it is
        self.assertEqual(tuple(unsigned[0, 0]), (0, 128, 255))

    def test_unknown_view(self):
        with self.assertRaises(ValueError):
            buffer_pngs.convert(planes(0, 0, 0), "depth")


if __name__ == "__main__":
    unittest.main()
