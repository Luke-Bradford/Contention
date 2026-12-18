"""Asset-free checks for the private face map."""
import unittest

import numpy as np

import patina_bake as bake
from patina_trace import samples, pivots


class Surfaces(unittest.TestCase):
    def setUp(self):
        self.points = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.], [1., 1., 0.], [0., 0., 1.]])
        self.faces = np.array([[0, 1, 2], [2, 1, 3]])
        pose = bake.shift([10., 20., 30.])@bake.KIT
        self.groups = [(pose, self.points[self.faces]), (np.eye(4), self.points[self.faces[1:]]),
                       (np.eye(4), self.points[self.faces[:1]])]
        self.draw = self.points@pose[:3, :3].T+pose[:3, 3]

    def match(self, indices):
        return bake.masks(self.groups, 0, (self.draw, np.array(indices)))

    def test_join(self):
        self.draw[0] += .001
        self.assertEqual(self.match([[4, 1, 0], [3, 1, 2], [2, 1, 0]]), [0, 3, 5])
        self.draw[0] += .002
        with self.assertRaises(ValueError):
            self.match(self.faces)

    def test_duplicate_cannot_hide_missing_face(self):
        with self.assertRaises(ValueError):
            self.match([[0, 1, 2], [2, 0, 1]])

    def test_no_guessing_near_coincident_vertices(self):
        self.groups[2][1][0, 0, 0] = .0005
        with self.assertRaises(ValueError):
            self.match(self.faces)

    def test_transform(self):
        pose = bake.pose({'translation': [1., 2., 3.], 'rotation': [0., 0., 1., 0.]})
        np.testing.assert_allclose(pose@[1., 2., 3., 1.], [99., 302., 197., 1.])
        with self.assertRaises(ValueError):
            bake.pose({'translation': [0.]*3, 'scale': [1., 2., 3.]})


class Probe(unittest.TestCase):
    def test_order_signs_and_bounds(self):
        rows = []
        for side in ('adc', 'edp'):
            for part, radius in ((0, 10), (1, 10), (1, 10), (2, 4)):
                for sign in (1, -1):
                    for state in range(5):
                        rows.append(f'{side}_mbt_ {part} {state} 0 0 0 {radius*sign} 0 0 1 {10 if part==2 else 0}'
                                    +' 0'*24)
        valid = '\n'.join(rows)
        self.assertEqual(len(list(samples(valid))), 80)
        for bad in (valid.replace('adc', 'edp', 1), valid.replace('0 0 0', 'nan 0 0', 1),
                    valid.replace('-10', '10', 1), valid[:-2], '\n'.join(rows[1:])):
            with self.assertRaises(ValueError):
                list(samples(bad))

    def test_pivot_coverage(self):
        text = '\n'.join(f'{side}_mbt_Turret{suffix} 146 60'
                         for suffix in ('', '_Damaged') for side in ('adc', 'edp'))
        self.assertEqual(len(pivots(text)), 4)
        for bad in (text+'\n'+text, text.replace('edp', 'adc'), text.replace('60', 'inf')):
            with self.assertRaises(ValueError):
                pivots(bad)
