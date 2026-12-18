import unittest

import numpy as np

from door_geometry import DOORS
from door_strip import cabin, groups, mesh, surfaces


class DoorStrip(unittest.TestCase):
    def test_cabin(self):
        pins = np.array([[70, 100, 126], [-90, 100, 126], [70, -100, 126], [-90, -100, 126]])
        rest = dict(pins_cm=dict(zip(DOORS, pins)))
        rotation = np.array([[0., 1, 0], [-1, 0, 0], [0, 0, 1]])
        offset = [2, 3, -10]
        m = dict(pins_cm=dict(zip(DOORS, pins@rotation.T+offset)), rotation=rotation)
        axes, origin = cabin(m, rest)
        np.testing.assert_allclose(axes, rotation)
        np.testing.assert_allclose(origin, offset)
        with self.assertRaises(ValueError):
            cabin(dict(m, rotation=-rotation), rest)
        m['pins_cm'][DOORS[-1]][1] += 2
        with self.assertRaises(ValueError):
            cabin(m, rest)

    def test_labels(self):
        vertices = np.arange(54).reshape(6, 3, 3)
        patches = dict(glass=vertices[4:], plate=vertices[1:3])
        labels = surfaces(vertices, patches, True)
        self.assertEqual(list(labels), ['hardware', 'plate', 'plate', 'hardware', 'glass', 'glass'])
        with self.assertRaises(ValueError):
            surfaces(vertices, patches, False)
        with self.assertRaises(ValueError):
            surfaces(vertices, dict(patches, glass=patches['plate']), True)
        with self.assertRaises(ValueError):
            surfaces(vertices, dict(patches, plate=patches['plate']+.01), True)

    def test_keep_thin_fitting_and_cut_by_side(self):
        tri = np.array([[-10., 102, 110], [0., 102, 140], [30., 102, 168]])
        bracket = tri.copy()
        bracket[0, 0] += .001
        tris = np.stack([tri, bracket, tri*[1, -1, 1]])
        labels = np.array(['plate', 'hardware', 'hardware'])
        text = '\n'.join(mesh('example', tris, True, labels))
        self.assertEqual(text.count('Surface::hardware'), 1)
        self.assertEqual(text.count('Surface::plate'), 1)
        self.assertIn('-9.99899960e+00f', text)
        with self.assertRaises(ValueError):
            mesh('example', tris, False, labels)
        with self.assertRaises(ValueError):
            mesh('example', tris*2, True)
        with self.assertRaises(ValueError):
            mesh('example', np.full_like(tris, np.nan), True)

    def test_every_triangle_once(self):
        for count in (1, 16, 17, 33, 991):
            centres = np.arange(count*3).reshape(count, 3) % 15
            batches = list(groups(centres, np.arange(count)))
            self.assertTrue(all(1 <= len(batch) <= 16 for batch in batches))
            np.testing.assert_array_equal(np.sort(np.concatenate(batches)), np.arange(count))
