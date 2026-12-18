"""Tests for the in-memory fire and smoke comparisons."""
import math
import unittest

from flare_check import expansion, footprint, motion, smoke_ratio


class RoofFire(unittest.TestCase):
    def test_uniform_brightness_cannot_pass_for_expansion(self):
        dim = [.25, .5, 0., 0.]
        bright = [.5, 1., 0., 0.]
        self.assertEqual(footprint(dim), footprint(bright))
        self.assertAlmostEqual(expansion(dim, [.25, .5, .25, .5]), 2.)
        for bad in (bright, [5.]*4, [0.]*4, [math.nan]*4, [-1., 4.]*2, [math.inf]*4, [1.]*5, []):
            with self.assertRaises(ValueError):
                expansion(dim, bad)

    def test_loop_includes_last_to_first(self):
        loop = [[.6+.25*math.sin(i*math.tau/64), .6+.25*math.cos(i*math.tau/64)] for i in range(64)]
        mid, seam, peak = motion(loop)
        self.assertTrue(0 < mid <= peak and 0 < seam <= peak)
        ramp = [[1.+.01*i] for i in range(64)]
        for bad in (loop[:-1], loop[:-1]+[loop[0]], loop[:-1]+[[1.]], ramp):
            with self.assertRaises(ValueError):
                motion(bad)

    def test_carbon_only_during_developed_daylight_fire(self):
        old = [.16, .05]
        dark = [.04, .05]
        self.assertAlmostEqual(smoke_ratio(old, dark, True)[0], .09/.21)
        self.assertEqual(smoke_ratio(old, old, False), (1., 0.))
        smoke_ratio(old, [.1601, .05], False)
        for new, developed in ((old, True), (dark, False), ([.05, .16], False),
                               ([], True), ([0., 0.], True), ([.1, math.nan], True)):
            with self.assertRaises(ValueError):
                smoke_ratio(old, new, developed)
