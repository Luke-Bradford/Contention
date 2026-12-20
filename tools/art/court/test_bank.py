"""Screening smoke volume, binding and motion tests. No private inputs."""

import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import bank_smoke
import numpy as np
from bank_layout import LEAN, RADIUS, WX, WY, camera_axes, centres, puffs
from bank_smoke import FOOT, FRAMES, LAYERS, NAME, SECONDS, Bank
from brew import PITCH


class Screen(unittest.TestCase):
    def test_release_resolution(self):
        with TemporaryDirectory() as td, patch.object(bank_smoke, "Bank", return_value=Bank(32)):
            folder = Path(td) / "Screen"
            with self.assertRaisesRegex(ValueError, "112"):
                bank_smoke.export(folder)
            self.assertFalse(folder.exists())

    def test_period(self):
        b = Bank(32)
        for t in (0.0, 0.125, 0.75):
            a = b.density(t)
            np.testing.assert_array_equal(a, b.density(1.0 + t))
            self.assertGreater(a.max(), 0.4)
            self.assertGreaterEqual(a.min(), 0)
        self.assertFalse(np.array_equal(b.density(0.5), b.density(0.75)))

    def test_packing_and_release(self):
        doc = json.loads(Path(__file__).with_name("bank_release.json").read_bytes())
        (row,) = doc["effects"]
        self.assertTrue(row["loop"])
        self.assertEqual(
            (row["duration_s"], row["frames"], row["tile_px"], row["grid"]), (SECONDS, FRAMES, 256, [8, 8])
        )
        self.assertEqual(row["pivot_uv"], [0.5, FOOT / 256])
        self.assertEqual((row["colour"], row["alpha"]), ("sRGB", "straight"))
        files = [NAME + s + ".png" for s in LAYERS]
        self.assertEqual([row["texture"], *row["data_linear"]], files)
        self.assertEqual(set(doc["sha256"]), set(files))
        for digest in doc["sha256"].values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        bank = Bank(32)
        for index in (0, 11, 47, 63):
            rgba, rlt, bbf = bank.tile(index)
            for layer in (rgba, rlt, bbf):
                self.assertEqual(layer.shape, (256, 256, 4))
                np.testing.assert_array_equal(layer[:, :, 3], rgba[:, :, 3])
                self.assertFalse(layer[[0, -1], :, 3].any() or layer[:, [0, -1], 3].any())
            core = rgba[..., 3] > 127
            self.assertGreater(core.sum(), 7500)
            for axis in np.moveaxis(np.dstack((rlt[:, :, :3], bbf[:, :, :3])), 2, 0):
                self.assertGreater(np.std(axis[core]), 5)
            self.assertFalse(np.array_equal(rlt, bbf))

    def test_orientation(self):
        for pitch in (PITCH[40], PITCH[150]):
            axes = np.array(camera_axes(pitch))
            np.testing.assert_allclose(axes @ axes.T, np.eye(3), atol=1e-7)
            self.assertAlmostEqual(np.linalg.det(axes), 1.0)
            self.assertGreater(axes[0, 0], 0)
            self.assertLess(axes[1, 2], 0)
            self.assertGreater(axes[2, 1], 0)

    def test_extent(self):
        self.assertEqual(len(set(centres())), 9)
        self.assertFalse(list(puffs(0, 1, density=0)))
        for i in range(9):
            for t in (0.0, 2.5, 8.0, 16.0, 26.0):
                sample = list(puffs(i, t))
                self.assertTrue(sample)
                for p in sample:
                    self.assertTrue(0 <= p.phase < 1 and 0 <= p.opacity <= 0.95)
                    for d in (0.0, 0.91 * LEAN * p.width):
                        self.assertLessEqual(math.hypot(p.x + WX * d, p.y + WY * d) + 0.44 * p.width, RADIUS)
                for a, b in zip(sample, puffs(i, t + 10.0), strict=True):
                    self.assertAlmostEqual(a.phase, b.phase)
