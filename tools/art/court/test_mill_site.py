"""Run without Blender or any private files."""
import unittest

import numpy as np

from mill_site import LO, HI, PLAN, fields, relief, elevations, roots, road, lane
from vale_plan import centre


class MillLaneTests(unittest.TestCase):
    def test_survey(self):
        self.assertEqual(HI-LO, 150)
        self.assertEqual(PLAN['views']['vale_01_village_40'], [510, 500, 40, 52])
        self.assertEqual(PLAN['views']['vale_05_lowsun_150'], [510, 510, 150, 52])
        y = np.arange(LO, HI)
        np.testing.assert_allclose(road(y), [centre(v) for v in y])

    def test_roots(self):
        a = np.array(list(roots()))
        self.assertEqual(len(a), 707)
        np.testing.assert_array_equal(a, np.array(list(roots())))
        x, y, height, variant, angle = a.T
        self.assertTrue(((a[:, :2] >= LO) & (a[:, :2] <= HI)).all())
        self.assertTrue(np.isfinite(angle).all())
        self.assertTrue(((variant >= 0) & (variant < 6)).all())
        self.assertTrue(((height > 0) & (height <= 15)).all())
        self.assertTrue((np.abs(x-road(y)) > 4).all())
        self.assertTrue((np.abs(y-lane(x))[x < 509] > 2.8).all())
        hedge = (x < 509) & (variant >= 3)
        self.assertTrue((np.abs(y-lane(x))[hedge] > 2.15+.42*height[hedge]).all())

    def test_wheel_tracks_and_grade(self):
        x, y = np.meshgrid(np.arange(LO, HI+1), np.arange(LO, HI+1))
        d = relief(x, y)
        self.assertLess(np.max(abs(d)), .5)
        self.assertTrue((d[x >= 508] == 0).all())
        self.assertTrue((d[y == 509] < .01).all())
        self.assertLess(relief(466, lane(466)+3), -.19)
        ink = fields(x, y)
        self.assertTrue(((ink >= 0) & (ink <= 1)).all())
        self.assertEqual(ink[0, :, 3].sum(), 0)
        self.assertGreater(fields(521, 490)[1], .9)
        self.assertGreater(fields(470, lane(470)+.8)[0], fields(470, lane(470))[0])

    def test_heights(self):
        surface = np.arange(9).reshape(3, 3)
        self.assertAlmostEqual(elevations(surface, 1.5, .5), 3.)
        for outside in (-1, 2, np.nan):
            with self.assertRaises(ValueError):
                elevations(surface, outside, 0.)
