"""Tests of the town-edge light and tree measurements (#735). Run: python -m unittest tools/unreal/test_town_edge_ratios.py"""
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_ratios as R  # noqa: E402
import town_edge_tree_metrics as M  # noqa: E402


class Ratios(unittest.TestCase):
    def frame(self, lit, shade):
        """A 1920 x 1080 frame, grey `lit` everywhere except a 40 x 40 square of grey `shade` at (100, 100)."""
        a = np.full((1080, 1920, 3), lit, np.uint8)
        a[80:120, 80:120] = shade
        path = os.path.join(tempfile.mkdtemp(), "f.png")
        Image.fromarray(a).save(path)
        return path

    def test_a_patch_ratio_is_the_linear_luminance_ratio(self):
        y = R.luminance(self.frame(200, 100))
        lit, shade = R.patch(y, (500, 500)), R.patch(y, (100, 100))
        self.assertAlmostEqual(lit / shade, (200 / 255) ** 2.2 / (100 / 255) ** 2.2, delta=0.15)
        self.assertGreater(lit / shade, 3.5)

    def test_the_gate_is_twenty_percent_of_the_target(self):
        self.assertEqual(R.TOLERANCE, 0.20)
        for name, s in R.SURFACES.items():
            for which in ("target", "game"):
                for x, y in s[which]:
                    self.assertTrue(R.HALF <= x < 1920 - R.HALF and R.HALF <= y < 1080 - R.HALF, (name, which, x, y))

    def test_blocks_skip_blocks_outside_the_mask(self):
        y = np.ones((1080, 1920))
        mask = np.zeros((1080, 1920), bool)
        mask[0:R.BLOCK * 3, 0:R.BLOCK * 3] = True
        self.assertEqual(len(R.blocks(y, mask)), 9)


class TreeMetrics(unittest.TestCase):
    def test_saturation_and_hue_of_known_colours(self):
        rgb = np.array([[[1.0, 0.5, 0.0], [0.5, 0.5, 0.5], [0.0, 1.0, 0.0]]])
        h, s = M.hsv_arrays(rgb)
        self.assertAlmostEqual(float(h[0, 0]), 30.0, places=3)
        self.assertAlmostEqual(float(s[0, 0]), 1.0)
        self.assertAlmostEqual(float(s[0, 1]), 0.0)
        self.assertAlmostEqual(float(h[0, 2]), 120.0, places=3)

    def test_the_outline_mask_scales_from_the_register_frame(self):
        o = {"outline": [[0, 0], [100, 0], [100, 100], [0, 100]]}
        m = M.outline_mask(o, (1920, 1080), (960, 540))      # a register frame half the size: the outline is drawn twice as large
        self.assertTrue(m[190, 190])
        self.assertFalse(m[210, 210])


if __name__ == "__main__":
    unittest.main()
