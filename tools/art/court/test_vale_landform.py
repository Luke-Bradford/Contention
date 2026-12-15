import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json

import numpy as np

from vale_landform import bake, distance, sample, sculpt, survey, publish
from vale_plan import build, height


class Grade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = build()[0]

    def section(self, points):
        x, y = np.array(points, 'f').T
        z, w = sculpt(x, y, self.world)
        old = survey(x, y, self.world['relief'])
        return old+w*(z-old), w

    def test_registration(self):
        points = [(x, y) for f in self.world['features'] if f['type'] == 'building'
                  for x, y in f['polygon']]
        points += [(513, 500), (464, 543), (0, 100), (320, 1024)]
        grade, w = self.section(points)
        np.testing.assert_array_equal(w, 0)
        np.testing.assert_allclose(grade, [height(*p) for p in points], atol=.00001)

    def test_water_and_fall(self):
        z, _ = self.section([(x, 520) for x in (600, 660, 692, 730, 760)])
        self.assertTrue(np.all(np.diff(z) < 0))
        self.assertGreater(z[-2], 0)
        self.assertLess(z[-1], -1)

    def test_lane_bank_and_ditch(self):
        (south, bed, ditch, north), _ = self.section([(286, y) for y in (486, 492, 495, 498)])
        self.assertGreater(min(south, north)-bed, .9)
        self.assertLess(ditch, bed)
        self.assertLess(bed, height(286, 492))

    def test_triangles_and_orientation(self):
        grid = np.array([[[0, 0], [1, 0]], [[2, 0], [4, 1]]], 'f')
        np.testing.assert_allclose(sample(grid, .375, .125), [1.5, .25])
        np.testing.assert_allclose(sample(grid, .125, .375), [2, .25])
        np.testing.assert_array_equal(sample(grid, .5, .5), [4, 1])
        np.testing.assert_array_equal(sample(grid, .55, -.1), [1, 0])
        line = [(0, 0), (0, 1), (1, 1), (1, 0), (0, 0)]
        np.testing.assert_allclose(distance(np.array([.5, 2]), np.array([.5]), line, True), [-.5, 1])
        np.testing.assert_allclose(distance(np.array([.5]), np.array([.5]), line+line[:1], True), [-.5])

    def test_atomic_bundle(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = {'file': 'grade.rg32f'}
            publish(root, good, b'first')
            with self.assertRaises(TypeError):
                publish(root, dict(good, invalid=object()), b'bad')
            self.assertEqual(list(root.iterdir()), [root/'grade.zip'])
            with ZipFile(root/'grade.zip') as bundle:
                self.assertEqual(json.loads(bundle.read('grade.json')), good)
                self.assertEqual(bundle.read(good['file']), b'first')

    def test_wrong_map(self):
        with self.assertRaises(ValueError):
            bake(dict(self.world, id='greybox_01'))
