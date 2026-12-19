"""Tests for shot_diff.py (#1174): the pixel count, the box and threshold checks, the pairing of a capture's stills."""
import contextlib
import io
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

import shot_diff


class ChangedTest(unittest.TestCase):
    def test_black_frames_change_nothing(self):
        black = np.zeros((4, 6))
        self.assertEqual(shot_diff.changed(black, black), 0)

    def test_counts_over_threshold_inside_box(self):
        a = np.zeros((4, 6))
        b = a.copy()
        b[0, 0] = 0.5   # outside the box below
        b[2, 3] = 0.5
        b[3, 5] = 0.003  # under the default threshold
        self.assertEqual(shot_diff.changed(a, b), 2)
        self.assertEqual(shot_diff.changed(a, b, box=(1, 1, 6, 4)), 1)
        self.assertEqual(shot_diff.changed(a, b, threshold=0.001), 3)

    def test_refuses_box_outside_image(self):
        a = np.zeros((4, 6))
        for box in ((0, 0, 7, 4), (0, 0, 6, 5), (-1, 0, 6, 4), (3, 0, 3, 4), (0, 2, 6, 1)):
            with self.assertRaisesRegex(ValueError, "not inside"):
                shot_diff.changed(a, a, box=box)

    def test_refuses_bad_threshold(self):
        a = np.zeros((2, 2))
        for threshold in (float("nan"), float("inf"), -0.1, 1.0):
            with self.assertRaisesRegex(ValueError, "threshold"):
                shot_diff.changed(a, a, threshold=threshold)

    def test_refuses_size_mismatch(self):
        with self.assertRaisesRegex(ValueError, "sizes differ"):
            shot_diff.changed(np.zeros((2, 2)), np.zeros((2, 3)))


class PairingTest(unittest.TestCase):
    def test_pairs_single_split_and_noise(self):
        with tempfile.TemporaryDirectory() as folder:
            frames = {"closed_01_a_single": 0, "closed_02_noise_a_single": 0, "closed_03_a_split": 255}
            for name, value in frames.items():
                Image.new("RGB", (3, 2), (value, value, value)).save(os.path.join(folder, name + ".png"))
            self.assertEqual(sorted(shot_diff.views(folder)), ["a_single", "a_split", "noise_a_single"])
            self.assertEqual(shot_diff.main([folder]), 0)
            with self.assertRaises(SystemExit):
                shot_diff.main([folder, "--box", "0", "0", "4", "2"])

    def test_prefix_with_underscores(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("door_shots_01_a_single", "door_shots_02_a_split"):
                Image.new("RGB", (3, 2)).save(os.path.join(folder, name + ".png"))
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(shot_diff.views(folder), {})
            self.assertIn("skipped door_shots_01_a_single.png", err.getvalue())
            self.assertEqual(sorted(shot_diff.views(folder, "door_shots")), ["a_single", "a_split"])


if __name__ == "__main__":
    unittest.main()
