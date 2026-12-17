"""Fast synthetic guards. The release check separately decodes all four films."""

from pathlib import Path
import unittest
import unittest.mock

import numpy as np

from volley_atlas import PULSES, TILE, control_path, impulse, phase
from volley_movie import clouds
from volley_review import highlights


class Volley(unittest.TestCase):
    def test_no_crossfade_into_another_clip(self):
        for k in range(4):
            tags = [phase(k, i / 64) for i in range(65)]
            self.assertEqual(set(tags), set(range(16 * k, 16 * k + 16)))
            self.assertEqual(tags[-1], 16 * k + 15)
        for k, age in ((4, 0), (-1, 1), (1, -0.01), (0, 1.001), (3, np.nan)):
            with self.assertRaises(ValueError):
                phase(k, age)

        for k in (True, np.bool_(False), 1.0, np.float64(2), None):
            with self.assertRaises(ValueError):
                phase(k, 0.5)
        self.assertIs(type(phase(np.int64(2), 0.5)), int)

    def test_control_path(self):
        with self.assertRaisesRegex(ValueError, "Saved/Court"):
            control_path(Path("other/Release"))
        with unittest.mock.patch.object(Path, "is_file", return_value=True):
            for folder in ("Release", "Organic/Volley/Release"):
                self.assertEqual(
                    control_path(Path("Saved/Court") / folder),
                    Path("Saved/Court/Combat/Followup/Textures/flash_tank.png"),
                )
        with unittest.mock.patch.object(Path, "is_file", return_value=False):
            with self.assertRaisesRegex(FileNotFoundError, "#950"):
                control_path(Path("Saved/Court/Other"))

    def test_improved_or_clear(self):
        highlights([0] * 4, [0] * 4)
        highlights([2] * 4, [1] * 4)
        for earlier in ([0] * 4, [1] * 4):
            with self.assertRaises(ValueError):
                highlights(earlier, [1] * 4)

    def test_contact_and_margin(self):
        shapes = []
        for seed in PULSES:
            rgba = impulse(seed, 0.2)
            self.assertEqual(rgba.shape, (TILE, TILE, 4))
            a = rgba[:, :, 3]
            self.assertTrue(a[-10:, 61:67].max() > 110)
            self.assertFalse(
                a[:3].any() or a[-3:].any() or a[:, :3].any() or a[:, -3:].any()
            )
            shapes.append(a > 70)
            self.assertFalse(impulse(seed, 1).any())
        for i, m in enumerate(shapes):
            for other in shapes[:i]:
                self.assertLess((m & other).sum() / (m | other).sum(), 0.85)

    def test_air_detaches_and_clears(self):
        anchors = [dict(axis=(1, 0, 0), centre=(0, 0, 0), start=(4, 0, 2))]
        self.assertFalse(list(clouds(anchors, 0)))
        one = list(clouds(anchors, 0.2))
        two = list(clouds(anchors, 0.8))
        self.assertEqual([p[6] for p in one], [False] * 6 + [True] * 7)
        self.assertEqual(len(list(clouds(anchors * 4, 0.2))), 52)
        for t, count in ((0.001, 3), (0.017, 3), (0.018, 5), (0.086, 13)):
            self.assertEqual(len(list(clouds(anchors, t))), count)
        self.assertTrue(
            all(
                np.linalg.norm(a[0] - b[0]) > 0.1 for a, b in zip(one, two, strict=True)
            )
        )
        self.assertTrue(all(0 < a[5] < 1 for a in one + two))
        self.assertFalse(list(clouds(anchors, 3.9)))
