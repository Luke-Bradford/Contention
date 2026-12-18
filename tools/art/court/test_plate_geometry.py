from pathlib import Path
import re
import unittest

import numpy as np

from plate_geometry import corners, rotation, verify
from plate_shader import CHART, PLANE_CM, PLANE_CM_TEXT


class PlateGeometry(unittest.TestCase):
    def setUp(self):
        self.q = np.array([[-160., 0., 0.], [0., 0., 0.], [0., 0., 52.], [-155., 17., 41.]])
        self.lower = self.q[[[0, 1, 2], [0, 2, 3]]]

    def test_pair_winding_and_diagonal(self):
        for key, winding in [('neg_front', [0, 1, 2]), ('pos_front', [0, 2, 1])]:
            pair = self.lower[:, winding]
            path = 'adc_ltv_'+key+'_bent_lod0.fbx'
            files = {path: {'faces_cm': {'plate': pair}}}
            q = corners(files, 'adc_ltv', key, 'bent')
            np.testing.assert_allclose(q, self.q)
            self.assertLess(verify(q, pair, path), 1.e-5)
            with self.assertRaises(ValueError):
                verify(q, pair[:, [0, 2, 1]], path)
            pair[1, 0, 2] += 3.
            with self.assertRaises(ValueError):
                corners(files, 'adc_ltv', key, 'bent')

    def test_excludes_trim_and_rejects_broken_coverage(self):
        name = 'adc_ltv_neg_front_bent_lod1.fbx'
        fitting = self.lower[0:1]*.25
        fitting[:, :, 1] = .14
        self.assertLess(verify(self.q, np.vstack([self.lower, fitting]), name), .001)
        for bad in (self.lower[:1], np.vstack([self.lower, self.lower]),
                    self.lower+.2, self.lower*np.nan):
            with self.assertRaises(ValueError):
                verify(self.q, bad, name)
        with self.assertRaises(ValueError):
            verify(np.zeros((4, 3)), self.lower, name)

    def test_plane_tolerance(self):
        source = Path(__file__).with_name('plate_scars.h').read_text(encoding='utf-8')
        # The public limit uses unsuffixed decimal syntax in both languages.
        for text, pattern in ((source, r'planeToleranceCm = ([.0-9]+);'), (CHART, r'height < ([.0-9]+) \|\|')):
            value, = re.findall(pattern, text)
            self.assertEqual(value, PLANE_CM_TEXT)
            self.assertEqual(float(value), PLANE_CM)
        self.assertEqual(PLANE_CM, .10)
        flat = self.q.copy()
        flat[3] = [-160., 0., 52.]
        faces = flat[[[0, 1, 2], [0, 2, 3]]]
        name = 'adc_ltv_neg_front_whole_lod0.fbx'
        for offset in (.05, .0999):
            self.assertAlmostEqual(verify(flat, faces+[0., offset, 0.], name), offset)
        for offset in (.10, .1001):
            with self.assertRaises(ValueError):
                verify(flat, faces+[0., offset, 0.], name)

    def test_normal_at_reciprocal_clamp(self):
        name = 'adc_ltv_neg_front_whole_lod0.fbx'
        for x in (.9999, 1., 1.0001):
            q = np.array([[0., 0., 0.], [x, 0., 0.], [x, 0., 1.], [0., 0., 1.]])
            faces = q[[[0, 1, 2], [0, 2, 3]]]
            if x > 1.:
                self.assertEqual(verify(q, faces, name), 0.)
            else:
                with self.assertRaises(ValueError):
                    verify(q, faces, name)

    def test_coarse_panel(self):
        flat = self.q.copy()
        flat[3] = [-160., 0., 52.]
        faces = flat[[[0, 1, 2], [0, 2, 3]]]
        centre = flat.mean(0)
        lod = centre + (faces-centre)*1.043 + [0., .32, 0.]
        name = 'edp_ltv_neg_front_whole_lod2.fbx'
        self.assertAlmostEqual(verify(flat, lod, name), .32)
        for bad in (faces, lod+[0., .25, 0.], centre+(faces-centre)*1.12):
            with self.assertRaises(ValueError):
                verify(flat, bad, name)

    def test_wreck_map_removes_translation(self):
        pins = np.array([[2., 3., 0.], [-2., 3., 0.], [2., -3., 0.], [-2., -3., 0.]])
        turn = np.array([[0., 1., 0.], [-.8, 0., .6], [.6, 0., .8]])
        target = pins@turn+[1., -3., 4.]
        np.testing.assert_allclose(rotation(pins, target), turn, atol=1.e-8)
        for bad in (target*2, target[:3], target*np.nan, np.ones_like(target)):
            with self.assertRaises(ValueError):
                rotation(pins, bad)
