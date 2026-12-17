"""Regression checks for physical recess, independent heating and persistent soot."""
from math import nan
import unittest

import numpy as np

from hearth import bounds, check_pair, panel, payload, sample, templates
from hearth_bake import SIZE, downsample, encode, section, slices, stain, transfer
from hearth_check import unpack

CLOCK = {'fps': 2, 'flux': [.2, .6, .8, 1.]}
HOLE = {'xz_m': [1.1, 1.4], 'span_m': [1., 1.15], 'lintel_m': 2.}


class WindowFire(unittest.TestCase):
    def test_geometry_stays_inside_after_nonuniform_scale(self):
        for w, h in ((.4, .675), (1., 1.125), (2.3, 1.975)):
            xyz, scale = bounds(dict(HOLE, span_m=[w, h]))
            for width in (.5, 1., 2.25):
                self.assertAlmostEqual((xyz[1]+.5*scale[1])*width, -.035*width)
            self.assertEqual((xyz[0], xyz[2]), tuple(HOLE['xz_m']))
            self.assertAlmostEqual(scale[0]/1.536, w)
            self.assertAlmostEqual(scale[2]*1.12/1.536, h)
        for bad in ([nan, 1.], [1., 0.], [-1., 2.]):
            with self.assertRaises(ValueError):
                bounds(dict(HOLE, span_m=bad))

    def test_panel_fits_free_wall_above_and_beside_pane(self):
        for w, h, side, top in ((1.2, 1.4, .3, 1.6), (1., 1., 0., 0.), (1.6, 3., .8, 3.)):
            (_, depth, z), (x, y, height), (u, v) = panel(w, h, side, top)
            self.assertAlmostEqual(x*u, w)
            self.assertAlmostEqual(height*v, h)
            self.assertAlmostEqual(depth+y/2, .024)
            self.assertAlmostEqual(z-height/2, 0.)
            self.assertLessEqual(x, w+side*2)
            self.assertLessEqual(height, h+top)
        with self.assertRaises(ValueError):
            panel(1., 1., 0., -.5)
        mark, = templates({'first': {'test': 9}}, {'test': {'openings': [
            dict(HOLE, span_m=[2., 1.]), HOLE]}})
        self.assertEqual(mark, (10, 1.1, 2.))

    def test_fire_clock_wrap_and_delayed_spread(self):
        self.assertEqual(sample(CLOCK, 1.), sample(CLOCK, 0.))
        self.assertAlmostEqual(sample(CLOCK, .875), .6)
        before, a = payload(CLOCK, 24., 1, [(.1, 1., 12.), (.62, 0., 0.)])
        after, b = payload(CLOCK, 24., 2, [(.1, 1., 12.), (.62, 1., 0.)])
        self.assertEqual(before[:5], after[:5])
        self.assertGreater(after[0], 4*after[1])
        self.assertEqual([k for k, _ in a], [0])
        self.assertEqual([k for k, _ in b], [0, 1])
        self.assertEqual(before[6], 0.)
        self.assertGreater(after[6], 0.)
        self.assertEqual(b[1][1][-1], 1.)
        self.assertAlmostEqual(b[1][1][0], .62)
        self.assertEqual(after[6], sample(CLOCK, b[1][1][0]))

    def test_hiding_and_reload_do_not_restart_or_clear_burn(self):
        args = (CLOCK, 41., 2)
        hot = payload(*args, [(.5, 1., 13.)])
        dark = payload(*args, [(.5, 0., 13.)])
        self.assertEqual(hot[0][:5], dark[0][:5])
        self.assertEqual(dark[1], [])
        self.assertEqual(hot, payload(*args, [(.5, 1., 13.)]))
        # The previous #1068 material takes over on collapse.
        fallen, fire = payload(CLOCK, 100., 3, [(.5, .8, 80.)])
        self.assertEqual(fallen, [0.]*10)
        self.assertEqual(len(fire), 1)
        for stage in (0, 4):
            self.assertEqual(payload(CLOCK, 100., stage, [(.5, .8, 80.)]), ([0.]*10, []))
        for invalid in ([(.2, 1., 5.)]*6, [(.2, 1., 12.)], [(nan, .1, 1.)], [(.5, nan, 1.)]):
            with self.assertRaises(ValueError):
                payload(CLOCK, 10., 1, invalid)

    def test_dark_and_missing_slots_do_not_shift_later_fires(self):
        slots = [(.04, 1., 8.), (.4, 0., 0.), (.55, .8, 4.), None, (.72, .75, 3.)]
        wall, live = payload(CLOCK, 8., 2, slots)
        self.assertEqual([i for i, _ in live], [0, 2, 4])
        self.assertEqual([i for i, level in enumerate(wall[5:]) if level], [0, 2, 4])
        self.assertGreater(wall[1], 0.)  # Smoking with no flame
        self.assertEqual(wall[3], 0.)   # Missing
        for stage in (-1, 5, True, 1.5):
            with self.assertRaises(ValueError):
                payload(CLOCK, 8., stage, slots)

    def test_ignition_age_survives_rebuild_and_timestamp_rounding(self):
        original = payload(CLOCK, 8., 1, [(.3, .6, 8.)])
        self.assertEqual(original, payload(CLOCK, 8., 2, [(.3, .6, 8.0005)]))
        with self.assertRaisesRegex(ValueError, 'ignition'):
            payload(CLOCK, 0., 2, [(.3, .6, 8.)])
        for elapsed in (nan, float('inf'), -.5):
            with self.assertRaises(ValueError):
                payload(CLOCK, 8., 2, [(.3, .6, elapsed)])

    def test_reset_clears_windows_even_after_the_clock_is_released(self):
        for stage in (0, 4):
            self.assertEqual(payload(CLOCK, 0., stage, [(.3, .9, 9.)]), ([0.]*10, []))
            self.assertEqual(payload(CLOCK, None, stage, None), ([0.]*10, []))

    def test_camera_separates_the_two_volumes(self):
        right = dict(HOLE, xz_m=[3., 1.4])
        check_pair([HOLE, right], 200)
        for holes, focus in (([HOLE], 200), ([right, HOLE], 200), ([HOLE, right], 175)):
            with self.assertRaises(ValueError):
                check_pair(holes, focus)

    def test_energy_saturates_before_uint8_conversion(self):
        values = encode(np.array([-1., 0., .25, 1., 1.1, 5.]))
        self.assertEqual(values.dtype, np.uint8)
        np.testing.assert_array_equal(values, [0, 0, 128, 255, 255, 255])
        with self.assertRaises(ValueError):
            encode(np.array([nan]))

    def test_atlas_orientation_and_reassembly(self):
        a = np.zeros(tuple(n*4 for n in SIZE)+(4,), 'u1')
        for i in range(64):
            a[section(i)] = i
        a[19, 7, 17, 2] = 203
        tex = slices(a)
        self.assertEqual(tex[128+7, 192+19, 2], 203)
        self.assertEqual(tex[-1, -1, 0], 63)
        np.testing.assert_array_equal(a, unpack(tex))
        with self.assertRaises(ValueError):
            section(64)
        with self.assertRaises(ValueError):
            slices(a[:, :, :-1])

    def test_volume_has_no_cut_faces(self):
        a = downsample(np.ones(tuple(2*n for n in SIZE), dtype='f'))
        b = transfer(np.stack((a, 2*a, .1*a), axis=-1))
        for axis in range(3):
            self.assertFalse(np.take(b, [0, -1], axis=axis).any())
        self.assertGreater(b[24, 16, 24, 0], .9)
        self.assertFalse(transfer(np.zeros((*SIZE, 3), 'f')).any())
        with self.assertRaises(ValueError):
            downsample(a)

    def test_streak_starts_at_its_own_lintel(self):
        mark = stain('panel', 0, HOLE)
        np.testing.assert_array_equal(mark, stain('panel', 0, HOLE))
        self.assertFalse(np.array_equal(mark, stain('panel', 1, HOLE)))
        # Local x=1.1 m, just above the head. The second window, two metres over, is cold.
        self.assertGreater(mark[35, 38, 0], .5)
        self.assertLess(mark[35, 95, 0], .01)
        self.assertLess(mark[35, 95, 1], .01)
        self.assertLess(mark[10, 38, 0], .03)
