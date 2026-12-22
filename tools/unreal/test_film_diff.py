"""Tests for film_diff.py (#1344): the changed-pixel mask, the blobs and the summary."""

import unittest

import numpy as np

import film_diff


class FilmDiffTest(unittest.TestCase):
    def test_changed_mask_uses_the_largest_channel_difference(self):
        a = np.zeros((2, 2, 3), dtype=np.uint8)
        b = a.copy()
        b[0, 0] = (0, 30, 0)  # one channel past the threshold
        b[1, 1] = (10, 10, 10)  # all channels under it
        m = film_diff.changed_mask(a, b, 24)
        self.assertTrue(m[0, 0])
        self.assertFalse(m[1, 1])
        self.assertEqual(int(m.sum()), 1)

    def test_blobs_join_touching_cells_and_drop_small_ones(self):
        m = np.zeros((40, 40), dtype=bool)
        m[0:4, 0:8] = True  # two cells side by side: one blob of 32 px
        m[20:22, 20:22] = True  # 4 px in one cell: a blob under min_px
        m[36:40, 36:40] = True  # a lone full cell: 16 px
        self.assertEqual(sorted(film_diff.blobs(m, cell_px=4, min_px=12)), [16, 32])
        self.assertEqual(film_diff.blobs(m, cell_px=4, min_px=20), [32])

    def test_summarise(self):
        s = film_diff.summarise([(0, []), (40, [40]), (100, [60, 30])])
        self.assertAlmostEqual(s["shown"], 2 / 3)
        self.assertEqual(s["median_blobs"], 1)
        self.assertEqual(s["median_changed_px"], 40)
        self.assertEqual(s["median_largest_px"], 50)  # median of 40 and 60


if __name__ == "__main__":
    unittest.main()
