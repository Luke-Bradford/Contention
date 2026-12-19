"""Test the one-shot controls, clamped edges and Unreal slice packing without a GPU."""
import math
import unittest

import numpy as np

from brew import DIMS, END, FRAMES, NAME, SIDE, SLOTS, TILES, event
from brew_gas import LAST
from brew_volume import atlas, shade
import hull_fire


class Ignition(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(SLOTS[NAME][:11], hull_fire.SLOTS[hull_fire.NAME])
        self.assertEqual(LAST, FRAMES)
        for phase in (0., .19, .72, 1.):
            samples = [event(i*END/100, phase, brewed=True) for i in range(100)]
            self.assertEqual(samples[0][0], 0.)
            self.assertEqual(samples[31], event(31*END/100, phase, brewed=True))
            self.assertTrue(all(a[0] < b[0] < FRAMES-1 for a, b in zip(samples, samples[1:])))
            self.assertTrue(all(abs(s[2]) <= 1 and s[2] != 0 for s in samples))
            self.assertEqual(len({s[1:] for s in samples}), 1)
            for t in (END, END+3, 600.):
                self.assertEqual(event(t, phase, brewed=True), (0.,)*3)
            self.assertEqual(event(.05, phase, brewed=False), (0.,)*3)
        self.assertLess(event(.2, .1, brewed=True)[2], 0.)
        self.assertGreater(event(.2, .6, brewed=True)[2], 0.)

    def test_invalid(self):
        for t, phase, brewed in ((-1., 0., True), (0., math.nan, True), (2., 1.2, False),
                                 (math.inf, .2, True), (.4, 0., 'false')):
            with self.assertRaises(ValueError):
                event(t, phase, brewed=brewed)

    def test_cooling(self):
        full = np.ones((SIDE,)*3, dtype='f')
        hot = shade(full, full*3, full, 10)
        soot = shade(full, full*3, full, 36)
        self.assertGreater(hot[..., 0].sum(), 0)
        self.assertGreater(soot[..., 3].sum(), 0)
        self.assertFalse(soot[..., :2].any())
        for axis in range(3):
            self.assertFalse(hot.take([0, -1], axis=axis).any())
        self.assertFalse(shade(full, full*3, full, FRAMES-1).any())

    def test_layout(self):
        x, y, z = DIMS[NAME]
        field = np.zeros((SIDE, SIDE, SIDE, 4), 'u1')

        def frames():
            for i in range(FRAMES):
                field[7, 9, 4, 3] = i+1 if i < FRAMES-1 else 0
                yield field

        sheet = atlas(frames())
        self.assertEqual(sheet.shape, (y*z//TILES, x*TILES, 4))
        for i in range(FRAMES):
            layer = (i//16)*SIDE+7
            row = (layer//TILES)*y+((i//4)%4)*SIDE+9
            col = (layer%TILES)*x+(i%4)*SIDE+4
            self.assertEqual(sheet[row, col, 3], i+1 if i < FRAMES-1 else 0)
        with self.assertRaises(ValueError):
            atlas([])
        with self.assertRaises(ValueError):
            atlas([field])
