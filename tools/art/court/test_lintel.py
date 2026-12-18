"""Projection, deposit continuity and contrast gates. No private kit needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from lintel_check import shared_area, tile, verify_overlap
from lintel_probe import camera, contrast, indices, regions, ratios


class WindowSoot(unittest.TestCase):
    def test_visible_masonry(self):
        x, y, z = 200., 0., 200.
        for h in (40, 150):
            for angle in (-45, 0, 45):
                eye, _, _ = camera(h, angle)
                distance = sum((a-b)**2 for a,b in zip(eye, (x,y,z)))**.5
                hole = dict(xz_m=(2., 1.), span_m=(1., 1.), lintel_m=1.6)
                zones = regions(h, angle, 3, 3, [hole], [0.]*4+[distance]+[0.]*4)
                self.assertEqual(zones, [[], [4], []])
                self.assertEqual(regions(h, angle, 3, 3, [hole], [distance+50.]*9), [[], [], []])

    def test_choose_pixels_before_dividing(self):
        clean = [.01, .5, .6, .2, .3]
        burnt = [.3, .4, .3, .02, .06]
        a, b, c = ratios(clean, burnt, [[0, 1], [2], [3,4]])
        self.assertAlmostEqual(a, .8)
        self.assertAlmostEqual(b, .5)
        self.assertAlmostEqual(c, .15)

    def test_masks(self):
        full = Image.new('L', (128, 128), 255)
        blank = Image.new('L', (128, 128))
        masonry = np.ones((128, 140), dtype=bool)
        opening = dict(lintel_m=1., xz_m=(2., .5), span_m=(1., .8))
        early, retained = shared_area(masonry, full, full, opening, (25., 10.))
        self.assertGreater(early, 0)
        self.assertEqual(early, retained)
        self.assertEqual(shared_area(masonry, full, blank, opening, (25., 10.)), (early, 0.))
        self.assertEqual(shared_area(~masonry, full, full, opening, (25., 10.)), (0., 0.))
        for bad in (0, 256):
            with self.assertRaises(ValueError):
                tile(full, bad)

    def test_registration(self):
        good = [(10., 9.)]*255
        verify_overlap(good)
        for bad in (good[1:], good+good[:1], [(10., 8.99)]*255, [(10., 10.)]*254+[(10., 0.)],
                    [(10., 11.)]*255, [(float('nan'), 10.)]*255):
            with self.assertRaises(ValueError):
                verify_overlap(bad)

    def test_wall_contrast(self):
        values = [(1., .96, 1.), (.99, .6, .89), (.98, .26, .55), (.18, .06, .07),
                  (1., .74, .94), (1., .35, .58), (.99, .10, .24), (.68, .07, .22)]
        contrast(values)
        for index, channel, wrong in ((5, 0, .89), (4, 1, .95), (6, 1, .35), (5, 2, .94),
                                      (1, 1, .34), (2, 2, .24), (7, 0, .40), (7, 0, 1.),
                                      (7, 1, .17), (7, 2, .05), (7, 2, .50)):
            changed = [list(v) for v in values]
            changed[index][channel] = wrong
            with self.assertRaises(ValueError):
                contrast(changed)

    def test_bad_coordinate_table(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'ruin_fire.json').write_text('{}', encoding='ascii')
            with self.assertRaises(ValueError):
                indices(root, root)
