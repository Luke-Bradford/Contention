import unittest

import numpy as np

from door_mass import inverse_diagonal, profile


class DoorMass(unittest.TestCase):
    def setUp(self):
        self.points = np.array([[-3, 0, -6], [3, 0, -6], [3, 0, 6], [-3, 0, 6]], float)
        self.faces = self.points[[[0, 1, 2], [2, 3, 0]]]

    def test_rectangular_sheet_and_offset(self):
        # Unit mass. The three moments are h^2/12, (h^2+w^2)/12 and w^2/12.
        centre = [-32., 7., 2.]
        inv = inverse_diagonal(self.faces+centre, centre)
        np.testing.assert_allclose(inv, [1/12, 1/15, 1/3])

    def test_support_order_and_side(self):
        for side, prefix in ((1, 'neg'), (-1, 'pos')):
            for end in ('front', 'rear'):
                key = prefix+'_'+end
                shape = profile([0, 0, 0], self.faces, self.points, key)
                self.assertEqual(shape, profile([0, 0, 0], self.faces, self.points[::-1], key))
                self.assertIn(f'}}, {side}, 4, {{', shape)

    def test_reject_bad_geometry(self):
        for faces in (self.faces*0, self.faces+42, np.full_like(self.faces, np.nan)):
            with self.assertRaises(ValueError):
                inverse_diagonal(faces, [0, 0, 0])
        for hull in (self.points[:3], self.points*100, np.tile(self.points, (17, 1)),
                     np.full_like(self.points, np.inf)):
            with self.assertRaises(ValueError):
                profile([0, 0, 0], self.faces, hull, 'neg_front')
