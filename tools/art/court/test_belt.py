"""Regression tests for comparisons of the deployed gun over lit grass."""
import math
import unittest

from belt import MAX_DARK_READS, check_frame, dark_sample, measure, require_contrast, summary


class ContrastTests(unittest.TestCase):
    def test_probe_requires_all_four_areas(self):
        points = [(0., 2., 35.5), (19., -54., 21.), (18.6, -41., 21.2), (5., -17., 28.)]
        check_frame(points)
        for i in range(len(points)):
            with self.assertRaises(ValueError):
                check_frame(points[:i]+points[i+1:])
        for scale in (.01, -1.):
            with self.assertRaises(ValueError):
                check_frame([tuple(x*scale for x in p) for p in points])

    def test_shared_support_includes_dark_and_bright_surfaces(self):
        # One of the two gun pixels blends into the grass in each version.
        count, changed, old, new = measure(3, [.4]*3, [.4, .1, .4], [.4, .4, .9])
        self.assertEqual((count, changed), (2, 2))
        self.assertAlmostEqual(old[0], .3)
        self.assertAlmostEqual(new[0], .5)
        self.assertAlmostEqual(old[1], .3/math.sqrt(2))
        self.assertAlmostEqual(new[1], .5/math.sqrt(2))

    def test_adjacent_pixels_use_both_axes_and_no_wrapping(self):
        empty = [0.]*6
        pair = [0., 0., 1., 4., 0., 0.]
        self.assertEqual(measure(3, empty, pair, pair)[2][0], 0.)
        corner = [0., 1., 4., 0., 5., 0.]
        self.assertAlmostEqual(measure(3, empty, corner, corner)[3][0], math.sqrt(12.5))

    def test_hidden_and_unchanged(self):
        self.assertEqual(measure(2, [0., 0.], [0., 0.], [0., 0.]), (0, 0, (0., 0.), (0., 0.)))
        self.assertEqual(measure(2, [0., 0.], [1., 1.], [1., 1.]), (2, 0, (0., 1.), (0., 1.)))

    def test_bad_readbacks(self):
        for frame in ([], [0.], [0., math.nan], [math.inf, 0.], [0., -.1]):
            with self.assertRaises(ValueError):
                measure(2, [0., 0.], frame, [0., 0.])
        with self.assertRaises(ValueError):
            measure(2, [0.]*3, [0.]*3, [0.]*3)

    def test_summary_uses_paired_ratios_and_rejects_missing_signal(self):
        a = (20, 6, (.25, .1), (.375, .05))
        b = (3, 1, (.4, .1), (.2, .25))
        internal, ground = summary([a, b])
        self.assertEqual(internal, (.5, 1., 1, 0))
        self.assertEqual(ground, (.5, 1.5, 1, 0))
        for row in ((0, 0, (0., 0.), (0., 0.)), (5, 0, (1., 1.), (1., 1.))):
            with self.assertRaises(ValueError):
                summary([a, row])

    def test_flat_stock_has_no_ratio_but_still_counts_gains(self):
        flat = measure(2, [0., 0.], [1., 1.], [.5, 1.5])
        self.assertEqual(summary([flat])[0], (None, None, 1, 1))
        loss = measure(2, [0., 0.], [.5, 1.5], [1., 1.])
        self.assertEqual(summary([flat, loss])[0], (0., 0., 1, 1))
        tie = measure(2, [0., 0.], [1., 1.], [.5, .5])
        self.assertEqual(summary([tie])[0], (None, None, 0, 1))

    def test_each_metric_must_gain_near_and_win_a_majority_far(self):
        win = (10, 5, (1., 1.), (2., 2.))
        for values in ((1., 2.), (2., 1.)):
            tie = (10, 5, (1., 1.), values)
            with self.assertRaises(ValueError):
                require_contrast([win, win, tie], 40)
            require_contrast([win, win, tie], 150)
            with self.assertRaises(ValueError):
                require_contrast([win, tie], 150)
        flat = (10, 5, (0., 1.), (1., 2.))
        require_contrast([flat], 150)
        with self.assertRaises(ValueError):
            require_contrast([flat, flat, (10, 5, (1., 1.), (.5, 2.))], 150)

    def test_no_median_requires_strict_majority_including_ties(self):
        # Zero baselines allow a tie or a gain. A loss needs a positive baseline.
        tie = (10, 5, (0., 1.), (0., 2.))
        gain = (10, 5, (0., 1.), (1., 2.))
        for rows in ([gain, tie], [gain, tie, tie], [tie, tie, tie]):
            with self.assertRaises(ValueError):
                require_contrast(rows, 150)
        self.assertEqual(require_contrast([gain, tie, gain], 150)[0], (None, None, 2, 3))
        with self.assertRaises(ValueError):
            require_contrast([gain], 80)

    def test_dark_read_waits_out_latency_but_is_bounded(self):
        reads = iter([[0.], [0.], [1.], [0.], [1.], [0.], [0.]])
        self.assertEqual(dark_sample(reads.__next__), ([0.], 5))
        steady = iter([[0.]]*4)
        self.assertEqual(dark_sample(steady.__next__), ([0.], 0))
        self.assertIsNone(next(steady, None))
        bright = iter([[1.]]*MAX_DARK_READS)
        with self.assertRaisesRegex(ValueError, 'Residual light'):
            dark_sample(bright.__next__)
        self.assertIsNone(next(bright, None))
        with self.assertRaisesRegex(ValueError, 'Invalid dark'):
            dark_sample(lambda: [math.nan])
