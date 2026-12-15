import unittest
import numpy as np
from vale_edges import path, hedges, PPM, masks
from vale_plan import build


class Edges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world, _, _, cls.layout = build()
        cls.rows = hedges(cls.world)

    def test_bend_and_joins(self):
        p, normal = path([(1, 2), (105, 2)], 1)
        np.testing.assert_allclose(p[[0, -1]], [[1, 2], [105, 2]])
        np.testing.assert_allclose(np.linalg.norm(normal, axis=1), 1)
        self.assertGreater(np.ptp(p[:, 1]), 1)

    def test_hedges(self):
        self.assertEqual(len(self.rows), 2644)
        self.assertEqual(sum(r['tree'] for r in self.rows), 96)
        self.assertEqual(self.rows, hedges(self.world))
        xy = np.array([row['xy'] for row in self.rows])
        radii = np.array([row['radius'] for row in self.rows])
        self.assertTrue(np.all(np.minimum(xy, 1024-xy) >= radii[:, None]))
        for t in self.world['terrain']:
            if 'line' not in t:
                continue
            line, _ = path(t['line'], 0)
            for start in range(0, len(line), 128):
                d = line[start:start+128, None, :] - xy
                margin = 6.6 if t['class']=='road' else 3.4
                self.assertTrue((np.sum(d*d, axis=-1) >= (margin+radii-.002)**2).all())

    def test_marks(self):
        colour, marks = masks(self.world, self.layout, self.rows)
        self.assertEqual(colour.size, (1024*PPM,)*2)
        self.assertEqual(marks.size, colour.size)
        for channel in marks.split():
            self.assertGreater(channel.getextrema()[1], 140)
