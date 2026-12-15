from collections import Counter
import unittest

import numpy as np

from vale_plan import build
from vale_vegetation import PPM, RADII, scatter, sites, sprays, terrain_grid


class Planting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = build()[0]
        cls.rows = scatter(cls.world)

    def test_species_and_repeatability(self):
        self.assertEqual(Counter(r['kind'] for r in self.rows),
                         dict(grass=17253, scrub=6486, rush=6703, fruit=108, alder=45))
        self.assertEqual(self.rows, scatter(self.world))

    def test_room(self):
        habitat, clear = sites(self.world)
        trees = [t['at'] for t in self.world['trees']]
        for r in self.rows:
            x, y, k = r['x'], r['y'], r['kind']
            self.assertGreaterEqual(min(x, y, 1024-x, 1024-y), r['radius'])
            self.assertLessEqual(r['radius'], RADII[k])
            i, j = round(x*PPM), round(y*PPM)
            self.assertTrue(clear[k][j, i])
            if k in ('alder', 'fruit'):
                self.assertGreater(min((x-u)**2+(y-v)**2 for u, v in trees), 4.998**2)
                trees.append((x, y))
            if k == 'rush':
                self.assertEqual(habitat[j, i], 2)
        for t in self.world['terrain']:
            if 'line' in t:
                for a, b in zip(t['line'], t['line'][1:]):
                    x, y = ((np.array(a)+b)*PPM//2).tolist()
                    for mask in clear.values():
                        self.assertFalse(mask[y, x])

    def test_planes(self):
        q = sprays(np.array([[[0, 0, 2], [1, 0, 1], [0, 1, 2]]]), 11, .1, 9)
        self.assertEqual(q.shape, (9, 4, 3))
        self.assertLess(np.max(np.linalg.norm(q[:, 0]-q[:, 2], axis=1)), .36)

    def test_tiles(self):
        with self.assertRaisesRegex(ValueError, 'Missing'):
            terrain_grid([])
        with self.assertRaisesRegex(ValueError, 'metre-spaced'):
            terrain_grid([np.array([[.42, 3, 0]])])
        y, x = np.indices((1025, 1025), dtype='f')
        points = np.stack((x, y, x-2*y), axis=-1)
        grid = terrain_grid([points[:513].reshape(-1, 3), points[512:].reshape(-1, 3)])
        self.assertEqual(grid[1024, 0], -2048)
        self.assertEqual(grid[0, 1024], 1024)
        self.assertEqual(grid[512, 0], -1024)

    def test_mismatched_seams(self):
        left, right = np.array([[1, 5, 9]]), np.array([[1, 5, 10]])
        for tiles in ([left, right], [right, left], [np.vstack((left, right))]):
            with self.assertRaisesRegex(ValueError, 'tile seam'):
                terrain_grid(tiles)
        with self.assertRaisesRegex(ValueError, 'Invalid'):
            terrain_grid([np.array([[1, 5, np.nan]]), left])
