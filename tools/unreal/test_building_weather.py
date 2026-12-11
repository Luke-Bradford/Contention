"""Tests for building_weather.py (#692): run `python -m unittest discover -s tools/unreal -p "test_building_weather.py"`."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_weather  # noqa: E402


class WeatherTest(unittest.TestCase):
    def test_same_seed_same_pixels(self):
        self.assertTrue(np.array_equal(building_weather.weather(), building_weather.weather()))
        self.assertTrue(np.array_equal(building_weather.tile_tone(), building_weather.tile_tone()))

    def test_weather_tiles_without_a_seam(self):
        w = building_weather.weather().astype(int)
        # the step across the wrap is no bigger than the typical step inside the image
        for axis in (0, 1):
            inside = np.abs(np.diff(w, axis=axis)).mean()
            wrap = np.abs(np.take(w, 0, axis=axis) - np.take(w, -1, axis=axis)).mean()
            self.assertLess(wrap, inside * 3 + 2)

    def test_broad_stain_is_calm_and_moss_is_sparse(self):
        w = building_weather.weather()
        self.assertGreater(w[..., 0].std(), 25)           # visible variation
        self.assertLess((w[..., 1] > 128).mean(), 0.35)   # moss only in patches

    def test_every_tile_has_one_tone_on_the_clay_grid(self):
        t = building_weather.tile_tone().astype(int)
        px = building_weather.TILE_PX
        # tile centre rows: the pixel a quarter tile in from each side of a tile agrees with its middle, in an even and an odd row
        for row in (0, 1):
            y = row * px + px // 2
            shift = px // 2 if row % 2 else 0
            for col in range(SIZE_TILES):
                x = (col * px + shift + px // 2) % building_weather.SIZE
                x2 = (col * px + shift + px // 4) % building_weather.SIZE
                self.assertLess(abs(t[y, x] - t[y, x2]), 4)
        self.assertGreater(len(np.unique(t[px // 2, ::px])), 4)   # tiles differ


SIZE_TILES = building_weather.SIZE // building_weather.TILE_PX

if __name__ == "__main__":
    unittest.main()
