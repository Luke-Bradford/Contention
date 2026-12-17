"""Tests for measured fire vent positions, soot registration and independent clearance checks."""
import unittest

import numpy as np
from PIL import Image

import ruin_burn as burn
import ruin_fire_check as check


def block(x0, z0, x1, z1):
    return [[(x0, z0), (x1, z0), (x1, z1)], [(x0, z0), (x1, z1), (x0, z1)]]


def wall():
    # Two-storey panel, one eccentric opening. The upper right is missing all the way to the sky.
    return np.array(block(0, 0, 4, .8)+block(0, .8, .6, 2)+block(1.7, .8, 4, 2)
                    +block(0, 2, 4, 2.4)+block(0, 2.4, 2, 5))


class BurntSections(unittest.TestCase):
    def test_open_edge_is_not_a_window_and_cannot_wrap_to_the_far_side(self):
        mask = np.ones((120, 120), dtype=bool)
        mask[25:75, :30] = False
        mask[25:75, 90:] = False
        mask[25:75, 45:75] = False
        for turns in range(4):
            opening, = burn.apertures(np.rot90(mask, turns))
            self.assertTrue(all(1.1 < v < 1.9 for v in opening['xz_m']))

    def test_one_metre_wall_pads_both_ends_of_a_wider_tile(self):
        wall_mask = np.ones((2*burn.PIXELS, burn.PIXELS), dtype=bool)
        wall_mask[burn.PIXELS:, :burn.PIXELS//2] = False
        points = np.array([-.25, 0., .49, .51, .99, 1., 4.25])
        np.testing.assert_array_equal(burn.crest_height(wall_mask, points), [1, 1, 1, 2, 2, 2, 2])

    def test_real_lintel_and_open_sky(self):
        mask = burn.projected(wall(), 4)
        opening, = burn.apertures(mask)
        np.testing.assert_allclose(opening['xz_m'], (1.15, 1.4), atol=.04)
        np.testing.assert_allclose(opening['span_m'], (1.1, 1.2), atol=.04)
        self.assertAlmostEqual(opening['lintel_m'], 2)
        self.assertGreater(check.clearance(wall(), opening['xz_m']), .51)

    def test_solid_in_one_lod_blocks_the_contact(self):
        original = burn.projected(wall(), 4)
        closed = burn.projected(np.array(block(0, 0, 4, 3)), 4)
        self.assertFalse(burn.apertures(np.logical_or.reduce([original, original, closed])))
        self.assertEqual(check.clearance(np.array(block(0, 0, 4, 3)), (1.15, 1.4)), 0)

    def test_smoke_and_flame_inside_a_low_opening(self):
        h = dict(xz_m=(1.15, 1.4), span_m=(1.1, 1.2))
        centre, smoke, flame = check.roots(h)
        self.assertEqual(centre, h['xz_m'])
        self.assertAlmostEqual(smoke[1], 1.675)
        self.assertAlmostEqual(flame[1], 1.125)
        for point in (smoke, flame):
            self.assertGreater(check.clearance(wall(), point), .32)
        self.assertEqual(check.clearance(wall(), (1.15, 2.0)), 0)

    def test_edge_on_member_and_reverse_winding(self):
        thin = np.array(block(1, 0, 1, 3))
        self.assertAlmostEqual(check.clearance(thin, (1.2, 1.4)), .2)
        self.assertAlmostEqual(check.clearance(wall()[:, ::-1], (1.15, 1.4)), .55)

    def test_recessed_flame_sees_the_reveal_but_not_the_back_wall(self):
        lip = np.array([[[-1., 0., 1.05], [1., 0., 1.05], [0., 0., 2.]]])
        views = list(check.sightlines())
        self.assertEqual(len(views), 6)
        for ray in views:
            self.assertFalse(check.occluded(lip, (0., .7), ray))
            self.assertTrue(check.occluded(lip, (0., 1.1), ray))
            self.assertTrue(check.occluded(lip[:, ::-1], (0., 1.1), ray))
            self.assertFalse(check.occluded(lip-[0., .1, 0.], (0., 1.1), ray))
        self.assertFalse(check.occluded(lip, (0., 1.), views[1]))
        self.assertTrue(check.occluded(lip, (0., 1.), views[4]))

    def test_breaks_leave_two_distinct_vent_anchors(self):
        mask = burn.projected(wall(), 4)
        mask[:, 45:49] = True
        left, right = sorted(burn.apertures(mask), key=lambda h: h['xz_m'])
        self.assertLess(left['xz_m'][0], 1.12)
        self.assertGreater(right['xz_m'][0], 1.23)

    def test_deposit_follows_the_lintel_at_both_scales(self):
        mask = burn.projected(wall(), 4)
        h, = burn.apertures(mask)
        layer = burn.deposit({'id': 'east'}, [h], [mask])
        np.testing.assert_array_equal(layer, burn.deposit({'id': 'east'}, [h], [mask]))
        self.assertFalse(np.array_equal(layer, burn.deposit({'id': 'west'}, [h], [mask])))
        self.assertFalse(burn.deposit({'id': 'blank'}, [], [mask])[..., 0].any())
        tile = Image.fromarray(np.uint8(np.clip(layer[..., 0]*255, 0, 255)))
        for camera in (40, 150):
            for angle in (0, 45):
                area = check.exposure(mask, tile, h, *check.footprint(camera, angle))
                self.assertGreater(area, 5.)
                wrong = dict(h, xz_m=[3.25, 1.4])
                self.assertLess(check.exposure(mask, tile, wrong, *check.footprint(camera, angle)), area*.1)

    def test_wrapped_grain(self):
        u, v = burn.grid(64)
        a = burn.noise(np.random.default_rng(2), u, v, 7)
        b = burn.noise(np.random.default_rng(2), u+1, v-1, 7)
        np.testing.assert_allclose(a, b, atol=1e-6)
        self.assertTrue(np.isfinite(burn.grain(64)).all())


if __name__ == '__main__':
    unittest.main()
