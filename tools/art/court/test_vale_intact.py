"""Numerical checks for the Vale finish. No editor or private files required."""
import unittest

import numpy as np

from vale_intact import atlas, centroid, charts, spill


class IntactTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(axis=0, bounds_m=[[-5, -3, 0], [5, 3, 8]],
                           wash=.84, phase=3.13, gap_m=.5,
                           gutters=[[[-5, 3, 6], [0, 3.09, 5.74]], [[.5, 3, 6], [5, 3, 6]]])

    def test_l_shaped_pivot(self):
        points = [[498, 372], [508, 372], [508, 384], [488, 384], [488, 378], [498, 378]]
        for polygon in (points, points[::-1]):
            np.testing.assert_allclose(centroid(polygon), [499+2/3, 379])
        with self.assertRaises(ValueError):
            centroid([[1, 1], [1, 2], [1, 3]])

    def test_projection(self):
        normals = np.array([[0, 0, 1], [0, -1, 0], [0, 1, 0], [-1, 0, 0], [1, 0, 0]])
        bounds = self.record['bounds_m']
        points = np.tile([0., 0., 4.], (5, 1))
        uv = charts(points, normals, normals[:, 2] > 0, bounds)
        np.testing.assert_allclose(uv, [[.5, .75], [.25, .125], [.75, .125],
                                        [.25, .375], [.75, .375]])
        points[1, 0] = np.nan
        with self.assertRaises(ValueError):
            charts(points, normals, normals[:, 2] > 0, bounds)

    def test_actual_gutter_break(self):
        record = self.record
        self.assertIsNotNone(spill(record))
        wet = atlas('west_1', record, False)
        dry = atlas('west_1', dict(record, gutters=[]), False)
        # Gutter damage on the positive Y wall must not stain the opposite wall or roof.
        self.assertTrue(np.any(wet[:128, 256:] < dry[:128, 256:]))
        np.testing.assert_array_equal(wet[:128, :256], dry[:128, :256])
        np.testing.assert_array_equal(wet[128:], dry[128:])
        record['gutters'][0][-1][1] = -3
        self.assertIsNone(spill(record))
        np.testing.assert_array_equal(atlas('west_1', record, False), dry)

    def test_stable_per_plot(self):
        ref = atlas('byre', self.record, True)
        self.assertEqual(ref.dtype, np.uint8)
        self.assertGreater(ref.min(), 0)
        self.assertGreater(ref.std(), 15)
        np.testing.assert_array_equal(ref, atlas('byre', self.record, True))
        self.assertFalse(np.array_equal(ref, atlas('barn', self.record, True)))
        self.assertFalse(np.array_equal(ref, atlas('byre', self.record, False)))
