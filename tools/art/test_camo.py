import unittest

import numpy as np

from camo import PATTERNS, field, generate, quantise


class Camo(unittest.TestCase):
    N = 256

    def test_deterministic(self):
        for p in PATTERNS:
            self.assertTrue(np.array_equal(generate(p, 4, self.N, 3), generate(p, 4, self.N, 3)), p)

    def test_seed_changes_pattern(self):
        self.assertFalse(np.array_equal(generate("organic", 4, self.N, 1), generate("organic", 4, self.N, 2)))

    def test_indices_in_palette(self):
        for p in PATTERNS:
            for k in (2, 4, 5):
                idx = generate(p, k, self.N, 5)
                self.assertGreaterEqual(int(idx.min()), 0)
                self.assertLess(int(idx.max()), k, f"{p} k={k}")

    def test_uses_several_colours(self):
        for p in PATTERNS:
            if p != "solid":  # solid is a single base colour by design
                self.assertGreaterEqual(len(np.unique(generate(p, 4, self.N, 9))), 3, p)

    def test_field_is_periodic(self):
        # Seamless by construction: every pattern is built from field() (periodic), quantise() on a block
        # grid aligned to the tile, and per-pixel thresholds. So test the building blocks: the step across
        # the wrap edge of a smooth field is no bigger than the typical interior step.
        f = field(np.random.default_rng(3), self.N, 40)
        for axis in (0, 1):
            a = np.moveaxis(f, axis, 0)
            interior = float(np.mean(np.abs(a[1:] - a[:-1])))
            seam = float(np.mean(np.abs(a[0] - a[-1])))
            self.assertLess(seam, interior * 1.5)

    def test_non_periodic_field_would_fail(self):
        # Guard the guard: a field with a real seam (linear ramp) fails the same check.
        ramp = np.tile(np.linspace(0, 1, self.N)[:, None], (1, self.N))
        self.assertGreater(float(np.mean(np.abs(ramp[0] - ramp[-1]))),
                           float(np.mean(np.abs(ramp[1:] - ramp[:-1]))) * 1.5)

    def test_quantise_grid_must_align(self):
        with self.assertRaises(ValueError):
            quantise(np.zeros((self.N, self.N)), 7)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            generate("organic", 1, self.N, 1)   # one colour
        with self.assertRaises(ValueError):
            generate("angular", 4, 1000, 1)     # not a power of two

    def test_dots_use_every_colour(self):
        self.assertEqual(len(np.unique(generate("dots", 5, 512, 2))), 5)

    def test_unknown_pattern(self):
        with self.assertRaises(ValueError):
            generate("tartan", 4, self.N, 1)


if __name__ == "__main__":
    unittest.main()
