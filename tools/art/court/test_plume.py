"""Regression checks for smoke sample placement during growth, clipping and wind."""
import unittest

import numpy as np

from plume import METRIC
from plume_check import DIMS, intervals, opacity, sightlines


class PlumeSampling(unittest.TestCase):
    def test_full_path_including_slivers_and_last_interval(self):
        rng = np.random.default_rng(916)
        n = 400
        x = rng.uniform(0., DIMS, size=(n, 3))
        y = rng.uniform(0., DIMS, size=(n, 3))
        v = y-x
        sheared = v.copy()
        sheared[:, 0] += rng.uniform(0., 1.25, n)*v[:, 2]
        span = np.linalg.norm(sheared, axis=1)
        ray = v/span[:, None]
        span[:4] = [1e-5, .01, .50, 1.]
        k, mid, width = intervals(x, ray, span, rng.random(n), 'plume')
        self.assertTrue(np.all(width >= 0))
        np.testing.assert_allclose(np.bincount(k, weights=width), span, atol=1e-12)
        np.testing.assert_allclose(np.bincount(k, weights=width*mid), span**2*.5, atol=1e-12)
        same = np.diff(k) == 0
        np.testing.assert_allclose((mid+width*.5)[:-1][same], (mid-width*.5)[1:][same], atol=1e-12)

    def test_growth_leaves_interior_points_fixed(self):
        # Extend each ray towards the camera without changing the far surface.
        direction = np.array([[.4, .2, -.8], [1.45, 0., -.6]])
        start = np.array([[4., 8., 25.], [1., 4., 16.]])
        depth = np.array([11., 9.])
        lod = np.array([0., 1.])
        for advance in (.03, .75, 1.25):
            k, t, _ = intervals(start, direction, depth, lod, 'plume')
            j, moved, _ = intervals(start-advance*direction, direction, depth+advance, lod, 'plume')
            for i in range(2):
                a = t[k == i]
                b = moved[j == i]-advance
                a, b = a[(a > 2) & (a < depth[i]-2)], b[(b > 2) & (b < depth[i]-2)]
                self.assertGreaterEqual(len(a), 3)
                np.testing.assert_allclose(a, b, atol=1e-12)

    def test_account_for_voxel_shape_and_limits(self):
        np.testing.assert_allclose(np.asarray(METRIC)/[48, 48, 64], .375)
        ray = np.array([[0., 0., -.8], [1.6, 0., -.8]])
        span = np.full(2, 10.)
        k, _, _ = intervals(np.array([[1., 1., 15.]]*2), ray, span, np.zeros(2), 'plume')
        self.assertGreater((k == 1).sum(), (k == 0).sum())
        for bad in (-1., 0., np.inf, np.nan):
            with self.assertRaises(ValueError):
                intervals(np.ones_like(ray), ray, np.array([1., bad]), np.zeros(2), 'plume')

    def test_constant_density_and_empty_volume(self):
        field = np.ones((48, 48, 64))*.25
        for height in (40, 150):
            eye, ray, rear = sightlines(height, 1.25, 2., 21., 16)
            rays = eye, ray[:96], rear[:96]
            np.testing.assert_array_equal(opacity(field*0, rays, 21., 'plume'), 0.)
            coarse = opacity(field, rays, 21., 'plume')
            fine = opacity(field, rays, 21., 'fine')
            self.assertLess(np.abs(coarse-fine).mean(), .004)
            self.assertTrue(np.all((coarse >= 0.) & (coarse <= 1.)))
