import unittest

import numpy as np

from vale_ground import bands, noise


class Ground(unittest.TestCase):
    def setUp(self):
        self.y, self.x = np.indices((63, 1024), 'f')/4
        self.masks = np.zeros((*self.x.shape, 3), 'uint8')
        self.palette = np.full_like(self.masks, 125)
        self.meadow = np.full_like(self.x, 99)

    def bake(self, sl=slice(None)):
        return bands(self.x[sl], self.y[sl], self.palette[sl], self.masks[sl], self.meadow[sl])

    def test_seam(self):
        for full, bottom in zip(self.bake(), self.bake(slice(17, None))):
            np.testing.assert_array_equal(full[17:], bottom)

    def test_scales(self):
        for length in (.3, .83, 2.7, 10):
            a = noise(self.x, self.y, length, 187)
            self.assertGreater(np.std(a), .22)
            for period in (4, 8, 16, 32, 64):
                self.assertGreater(np.std(a[:, period*4:]-a[:, :-period*4]), .09)

    def test_surface(self):
        colour, dry = self.bake()
        self.masks[..., 1:] = 255
        mud, wet = self.bake()
        self.assertLess(wet[..., 0].mean(), dry[..., 0].mean()*.3)
        self.assertGreater(wet[..., 1:].mean(), dry[..., 1:].mean())
        self.assertLess(mud.mean(), colour.mean())

    def test_rows_follow_bearing(self):
        self.meadow.fill(0)
        a = self.bake()[0]
        self.meadow.fill(np.pi/2)
        self.assertGreater(np.std(self.bake()[0].astype(float)-a), 5)
