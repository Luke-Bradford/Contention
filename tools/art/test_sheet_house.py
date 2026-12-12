"""Tests of the sheet-house tools (#746): opening finder, gable lines, region measuring. Run: python -m unittest tools/art/test_sheet_house.py"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "sheet_house"))
import measure_regions as MR  # noqa: E402
import prep_sheets as P  # noqa: E402


def wall(w=640, h=360):
    img = np.full((h, w, 3), (170, 150, 110), np.uint8)
    for x0 in (60, 300):                       # two windows: dark panes split by a light glazing bar, plus a frame ring
        img[60:150, x0 - 6:x0 + 106] = (225, 220, 205)
        img[66:144, x0:x0 + 48] = (15, 15, 18)
        img[66:144, x0 + 54:x0 + 100] = (15, 15, 18)
    img[300:360] = (60, 60, 60)                # a dark plinth the finder must ignore
    return img


def lum_red(img, plinth_v):
    a = img.astype(float)
    return P.luma(a), plinth_v, a[..., 0] - a[..., 2]


class Openings(unittest.TestCase):
    def test_finds_one_rectangle_per_window_and_ignores_the_dark_plinth(self):
        rects = P.find_openings(*lum_red(wall(), 60 / 360))
        self.assertEqual(len(rects), 2)
        for u0, v0, u1, v1 in rects:
            self.assertLess(u0, u1)
            self.assertGreater(v0, 0.5)            # upper part of the sheet (v counts from the bottom)

    def test_a_streaky_grey_glass_pane_is_found_at_a_higher_threshold(self):
        img = wall()
        img[66:144, 60:108] = (70, 70, 75)         # glass of the first window is grey, not black
        rects = P.find_openings(*lum_red(img, 60 / 360))
        self.assertEqual(len(rects), 2)

    def test_a_tall_dark_box_is_a_door_that_runs_to_the_ground(self):
        img = np.full((360, 640, 3), (170, 150, 110), np.uint8)
        img[150:352, 300:380] = (45, 30, 25)
        rects = P.find_openings(*lum_red(img, 40 / 360))
        self.assertEqual(len(rects), 1)
        self.assertEqual(rects[0][1], 0.0)

    def test_gable_lines_read_the_grey_corners(self):
        img = np.full((400, 400, 3), (128, 128, 128), np.uint8)
        img[200:, :] = (200, 160, 90)              # wall below row 200
        for y in range(40, 200):                   # triangle from the apex (row 40) down to the eave (row 200), full width at the eave
            half = int((y - 40) / 160 * 200)
            img[y, 200 - half:200 + half] = (200, 160, 90)
        path = os.path.join(tempfile.mkdtemp(), "g.png")
        Image.fromarray(img).save(path)
        eave, apex = P.gable_lines(path)
        self.assertAlmostEqual(eave, 0.5, delta=0.02)
        self.assertAlmostEqual(apex, 0.9, delta=0.03)


class Chroma(unittest.TestCase):
    def test_limit_keeps_brightness_and_clips_each_channel_to_the_band(self):
        g = MR.limit_chroma(np.array([0.5, 1.0, 2.0]), 0.10)
        self.assertAlmostEqual(float(np.exp(np.log(g).mean())), 1.0, delta=0.05)   # brightness (geometric mean) of the clipped gain stays near 1
        self.assertLessEqual(float(g.max() / g.min()), 1.1 / 0.9 + 1e-9)

    def test_a_grey_has_no_chroma(self):
        self.assertEqual(MR.chroma(np.array([80.0, 80.0, 80.0])), 0.0)


class Regions(unittest.TestCase):
    def test_ratio_is_game_over_target_and_boxes_scale_with_the_game_frame(self):
        target = Image.new("RGB", (100, 50), (100, 100, 100))
        game = Image.new("RGB", (200, 100), (110, 90, 100))
        spec = {"regions": {"r": {"box": [10, 10, 40, 40], "sheet": "long"}}}
        rows = MR.measure(spec, target, game)
        self.assertEqual([round(float(v), 2) for v in rows["r"]["ratio"]], [1.1, 0.9, 1.0])

    def test_every_house_spec_has_regions_that_name_a_sheet_and_gains_for_all_sheets(self):
        specs = os.path.join(HERE, "sheet_house", "specs")
        for f in sorted(os.listdir(specs)):
            with open(os.path.join(specs, f), encoding="utf-8") as fh:
                spec = json.load(fh)
            self.assertEqual(sorted(spec["gain"]), ["chimney", "end", "long", "roof"], f)
            self.assertEqual(sorted(spec["sheet_m"]), ["chimney", "end", "long", "roof"], f)
            for name, r in spec["regions"].items():
                self.assertIn(r["sheet"], spec["gain"], f"{f} {name}")
                self.assertEqual(len(r["box"]), 4)


if __name__ == "__main__":
    unittest.main()
