"""Physical checks at survey coordinates. No Blender or external data needed."""
import unittest

import numpy as np

from mill_earth import FineGrade, PADS, noise, terrain, routes
from mill_site import LO, HI, road, lane, elevations


class EarthTests(unittest.TestCase):
    def test_lattice_limits(self):
        x, y = np.meshgrid([LO, HI], [LO, HI])
        for spacing in (.31, 1.15, 3.1, 10.):
            self.assertTrue(np.isfinite(noise(x, y, spacing, 7)).all())
        for outside in (LO-.0001, HI+.0001, np.inf, np.nan):
            for a, b in [(outside, LO), (HI, outside)]:
                with self.assertRaisesRegex(ValueError, 'outside'):
                    noise(a, b, .31, 7)
        with self.assertRaisesRegex(ValueError, 'spacing'):
            noise(x, y, 0, 7)

    def test_tile_seams_and_building_pads(self):
        x, y = np.meshgrid(*[np.linspace(LO, HI, 301)]*2)
        grade, rgb, masks = terrain(x, y)
        for data in (grade, rgb, masks):
            self.assertTrue(np.isfinite(data).all())
        self.assertTrue(((masks >= 0) & (masks <= 1)).all())
        self.assertTrue(((rgb >= 0) & (rgb <= 1)).all())
        self.assertLess(np.max(abs(grade)), 1.)
        for edge in (grade[:, 0], grade[:, -1], grade[0], grade[-1]):
            np.testing.assert_array_equal(edge, 0)
        np.testing.assert_array_equal(grade[abs(x-road(y)) < 4.9], 0)
        for x0, y0, x1, y1 in PADS:
            on_pad = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
            np.testing.assert_array_equal(grade[on_pad], 0)

    def test_wheel_bed_and_ditch(self):
        axis = np.arange(455., 497., .125)
        y = lane(axis)+np.array([0, .83, 3.3, 4.8, -2.9])[:, None]
        x = np.broadcast_to(axis, y.shape)
        grade, _, fields = terrain(x, y)
        crown, rut, ditch, lip, bank = grade.mean(axis=1)
        self.assertLess(rut, crown-.05)
        self.assertLess(ditch, lip-.09)
        self.assertGreater(bank, crown+.06)
        soil, _, wet, cover = fields.mean(axis=1).T
        self.assertGreater(soil[1], soil[0]+.28)
        self.assertGreater(wet[2], wet[3]+.5)
        self.assertLess(cover[1], .01)
        self.assertGreater(cover[4], .62)

    def test_parallel_tracks_do_not_loop_around_the_gate(self):
        x = np.array([509.83, 509., 508.17, 504.])
        y = np.array([471., 471.83, 471., 471.69])
        _, _, tyre = routes(x, y, x*0, y*0)
        np.testing.assert_array_equal(tyre[:2], 0)
        self.assertLess(tyre[2], .25)
        self.assertGreater(tyre[3], .55)

    def test_mask_slices_match(self):
        x, y = np.meshgrid(np.linspace(449, 571, 79), np.linspace(466, 538, 93))
        full = terrain(x, y)
        for part in (slice(0, 53), slice(53, None)):
            for reference, band in zip(full, terrain(x[part], y[part])):
                np.testing.assert_allclose(reference[part], band, atol=1.e-6)

    def test_dressing_uses_submetre_detail(self):
        base = np.full((610, 610), 13., 'f')
        delta = np.zeros((901, 901), 'f')
        delta[300, 300] = -.2
        fine = FineGrade(base, delta)
        self.assertAlmostEqual(elevations(fine, 485, 485), 12.8)
        self.assertAlmostEqual(elevations(fine, 485+1/12, 485), 12.9)
        x = np.array([434.99, 435., 585., 588.])
        np.testing.assert_array_equal(elevations(fine, x, 490), 13.)
        np.testing.assert_array_equal(base, 13.)
