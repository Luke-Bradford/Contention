import unittest
import numpy as np
from vale_edges import path, hedges, PPM, masks
from vale_plan import build, centre
from vale_aprons import crossing, nearest_vertex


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

    def test_height_indices(self):
        import json
        values = json.loads('[0, 1.5, 2.5, 3.75, 1024]')
        expected = [0, 2, 2, 4, 1024]
        np.testing.assert_array_equal(nearest_vertex(np.array(values, 'f')), expected)
        self.assertEqual([int(nearest_vertex(v)) for v in values], expected)
        for bad in (np.nan, -1, 1025):
            with self.assertRaisesRegex(ValueError, 'terrain'):
                nearest_vertex(bad)

    def test_gravel_entrance(self):
        for strip in self.world['terrain']:
            if 'line' not in strip or strip['id'] == 'main_road':
                continue
            for x, y in (strip['line'][0], strip['line'][-1]):
                if abs(x-centre(y)) >= 6:
                    continue
                side = 1 if x > centre(y) else -1
                width = 3.65 if strip['id'].endswith('_lane') else 2.21
                faces = list(crossing(y, side, width, lambda x, y: 0))
                pts = np.array([p for p, _ in faces])
                # Check either diagonal that FBX triangulation can pick.
                for a, b, c in [(0, 1, 2), (0, 2, 3), (1, 2, 3), (1, 3, 0)]:
                    normal = np.cross(pts[:, b]-pts[:, a], pts[:, c]-pts[:, a])
                    self.assertGreater(normal[:, 2].min(), 0)
                self.assertTrue(np.all(pts[:20, :, 2].max(axis=1) > 0))
                far = pts[-20:, (1, 2), 2]
                self.assertLess(far.max(), 0)
                colours = np.array([c for _, (_, c) in faces])
                self.assertGreater(colours.min(), 0)
                self.assertLessEqual(colours.max(), 1)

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
