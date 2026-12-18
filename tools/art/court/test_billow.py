"""Asset-free tests of the shell plume from density to packed game frames."""
import unittest
from unittest.mock import patch

import numpy as np

import billow
from billow_tracer import STEP, carry, source, trilinear


class ShellSmoke(unittest.TestCase):
    def test_interpolation_in_cache_space(self):
        x, y, z = np.indices((5, 6, 7), dtype='f')
        points = np.array([[1.75, 2., 4.5], [.5, 3.25, 3.25]], 'f')
        np.testing.assert_allclose(trilinear(2*x+3*y-z, points), points @ [2., 3., -1.])

    def test_carry_with_changing_cache_bounds(self):
        density = np.zeros((16, 12, 10), 'f')
        density[1:-1, 1:-1, 1:-1] = .2
        velocity = np.zeros((*density.shape, 3), 'f')
        inlet = source(64)
        first, old = carry(density, (9, 6, 30), velocity, inlet, None)
        self.assertGreater(first.max(), 1.5*density.max())
        np.testing.assert_array_equal(first, carry(density, (9, 6, 30), velocity, source(64), None)[0])
        velocity[..., 0] = 1./STEP
        moved, _ = carry(density, (10, 6, 30), velocity, inlet, old)
        still, _ = carry(density, (10, 6, 30), 0.*velocity, inlet, old)
        self.assertLess(np.abs(first-moved).sum(), .3*np.abs(first-still).sum())
        for m in (first, moved, still):
            np.testing.assert_array_equal(m > 0, density > 0)
            self.assertAlmostEqual(float(m.sum()/density.sum()), 1., places=5)
        with self.assertRaises(ValueError):
            carry(density, (0, 0, 0), velocity[..., 0], inlet, None)
        with self.assertRaises(ValueError):
            carry(0.*density, (0, 0, 0), velocity, inlet, None)

    def test_scatter_light_from_all_six_directions(self):
        # Dense isolated cube. Compare each exposed edge to its own far side.
        gas = np.zeros((28, 20, 28), 'f')
        gas[2:-2, 2:-2, 2:-2] = .9
        light = billow.directions(gas, (98, 50, 69), 25.)
        rgb, rlt, bbf = billow.encode(light)
        for layer in (rlt, bbf):
            np.testing.assert_array_equal(rgb[..., 3], layer[..., 3])
        a = rgb[..., 3].astype(float)
        self.assertGreater(a.max(), 180)
        x = int(np.rint(np.sum(a*billow.X)/a.sum()))
        y = int(np.rint(np.sum(a*billow.Y)/a.sum()))
        self.assertAlmostEqual(x, 127.5, delta=.6)
        self.assertAlmostEqual(y, 246.-.5-83.*256/(224*.77), delta=1.)
        self.assertGreater(rlt[y, x+13, 0], rlt[y, x+13, 1])
        self.assertLess(rlt[y, x-13, 0], rlt[y, x-13, 1])
        self.assertGreater(rlt[y-13, x, 2], bbf[y-13, x, 0])
        self.assertLess(rlt[y+13, x, 2], bbf[y+13, x, 0])
        self.assertGreater(bbf[y, x, 2], bbf[y, x, 1])
        self.assertGreater(rgb[y-13, x, 0], rgb[y+13, x, 0])

    def test_straight_colour_and_soft_guard(self):
        pixels = np.ones((256, 256, 7), 'f')
        pixels[..., 1:] *= .4
        bright = billow.encode(pixels)
        faint = billow.encode(pixels*.25)
        for a, b in zip(bright, faint):
            np.testing.assert_array_equal(a[..., :3], b[..., :3])
            self.assertEqual(a[120, 120, 3], 255)
            self.assertEqual(b[120, 120, 3], 64)
            self.assertFalse(a[:, np.r_[:8, -8:0], 3].any())
            self.assertFalse(a[np.r_[:8, -8:0], :, 3].any())
            self.assertTrue(0 < a[12, 128, 3] < 255)

    def test_retime_consumes_every_solver_frame_once(self):
        with patch('billow.directions', side_effect=lambda frame, strength: np.array(float(frame))), \
                patch('billow.encode', side_effect=float):
            seq = list(billow.exposure(iter((k,) for k in range(1, 81))))
        self.assertEqual(len(seq), 64)
        self.assertEqual((seq[0], seq[-1]), (1., 80.))
        self.assertTrue(np.all(np.diff(seq) > 0))
        self.assertGreater(seq[1]-seq[0], seq[-1]-seq[-2])
        self.assertEqual(billow.extinction(0), 0)
        self.assertEqual(billow.extinction(63), 0)
        self.assertTrue(all(billow.extinction(i) > 0 for i in range(1, 63)))
        with self.assertRaises(ValueError):
            billow.source_time(64)
