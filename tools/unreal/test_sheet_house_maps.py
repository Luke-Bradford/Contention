"""Tests of the sheet house's normal maps (#744). Run: python -m unittest tools/unreal/test_sheet_house_maps.py"""
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sheet_house_maps as M  # noqa: E402


def height_png(rows):
    path = os.path.join(tempfile.mkdtemp(), "h.png")
    Image.fromarray(np.asarray(rows, np.uint8)).save(path)
    return path


class NormalMaps(unittest.TestCase):
    def test_a_flat_height_sheet_is_a_flat_normal(self):
        n = np.asarray(M.normal_from_height(height_png(np.full((32, 32), 128)), 1.0, 0.02))
        self.assertTrue((abs(n[..., 0].astype(int) - 128) <= 1).all() and (abs(n[..., 1].astype(int) - 128) <= 1).all())
        self.assertTrue((n[..., 2] >= 254).all())

    def test_a_ramp_rising_to_the_right_tilts_the_normal_left(self):
        ramp = np.tile(np.linspace(0, 255, 64), (64, 1))
        n = np.asarray(M.normal_from_height(height_png(ramp), 0.5, 0.05, blur=0.0))
        self.assertLess(n[32, 32, 0], 120)               # red below 128: the slope faces left
        self.assertAlmostEqual(int(n[32, 32, 1]), 128, delta=2)

    def test_directx_green_points_down_the_image(self):
        ramp = np.tile(np.linspace(0, 255, 64)[:, None], (1, 64))     # rises towards the bottom of the image
        n = np.asarray(M.normal_from_height(height_png(ramp), 0.5, 0.05, blur=0.0))
        self.assertLess(n[32, 32, 1], 120)


if __name__ == "__main__":
    unittest.main()
