"""Tests for the in-memory fire and smoke comparisons."""
from hashlib import sha256
import json
import math
from pathlib import Path
import unittest

from flare_check import expansion, footprint, motion, smoke_ratio


class RoofFire(unittest.TestCase):
    def test_material_delivery_reuses_original_packs(self):
        here = Path(__file__).parent
        pins = json.loads((here/'flare_release.json').read_bytes())
        self.assertEqual(pins['path'], 'Saved/Court/Flare1035')
        self.assertEqual(set(pins['sha256']), {
            f'Install/Content/Bench/Court/Flare/M_{name}.uasset'
            for name in ('Gable', 'RoofSmoke', 'RoofPlume')})
        for digest in pins['sha256'].values():
            self.assertRegex(digest, r'\A[0-9a-f]{64}\Z')
        self.assertEqual(pins['dependencies'], {
            name: sha256((here/name).read_bytes()).hexdigest()
            for name in ('gable_release.json', 'column_release.json', 'plume_release.json')})

    def test_uniform_brightness_cannot_pass_for_expansion(self):
        dim = [.25, .5, 0., 0.]
        bright = [.5, 1., 0., 0.]
        self.assertEqual(footprint(dim), footprint(bright))
        for gain in (.01, 1., 100.):
            before = [q*gain for q in dim]
            after = [q*gain for q in bright[:2]]*2
            self.assertAlmostEqual(expansion(before, after), 2.)
            with self.assertRaises(ValueError):
                expansion(before, [q*2 for q in after])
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
        for new, developed in ((old, True), (dark, False), ([.05, .16], False), ([.1601, .05], False),
                               ([], True), ([0., 0.], True), ([.1, math.nan], True)):
            with self.assertRaises(ValueError):
                smoke_ratio(old, new, developed)
