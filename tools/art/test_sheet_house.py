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


class Frame(unittest.TestCase):
    def test_a_box_with_x0_past_x1_is_refused(self):
        with self.assertRaises(ValueError):
            MR.region_mean(Image.new("RGB", (100, 50), (1, 2, 3)), [40, 10, 20, 40], (1.0, 1.0))

    def test_a_region_outside_the_frame_is_refused_not_averaged(self):
        with self.assertRaises(ValueError):
            MR.region_mean(Image.new("RGB", (100, 50), (1, 2, 3)), [90, 10, 120, 40], (1.0, 1.0))

    def test_apply_does_not_write_nan_gains(self):
        d = tempfile.mkdtemp()
        spec = {"id": "h", "gain": {"long": [1, 1, 1]}, "regions": {"r": {"box": [0, 0, 10, 10], "sheet": "long"}}}
        sp = os.path.join(d, "h.json")
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        t, g = os.path.join(d, "t.png"), os.path.join(d, "g.png")
        Image.new("RGB", (20, 20), (100, 100, 100)).save(t)
        Image.new("RGB", (20, 20), (0, 0, 0)).save(g)          # a black game frame: ratio 0
        old = sys.argv
        sys.argv = ["m", "--target", t, "--game", g, "--spec", sp, "--apply"]
        try:
            with self.assertRaises(SystemExit):
                MR.main()
        finally:
            sys.argv = old
        with open(sp, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["gain"]["long"], [1, 1, 1])


class SpecKeys(unittest.TestCase):
    # every key a spec may carry, and where it is read
    READ_BY_BUILDER = {"id", "L", "W", "eave", "ridge", "ends", "oh_eave", "oh_verge", "front", "plinth_m", "sheet_m", "chimneys", "trim"}
    READ_BY_TOOLS = {"gain", "sat", "gain_tie", "regions", "openings", "relief_m"}

    def test_no_spec_carries_a_key_nothing_reads(self):
        specs = os.path.join(HERE, "sheet_house", "specs")
        for f in sorted(os.listdir(specs)):
            with open(os.path.join(specs, f), encoding="utf-8") as fh:
                extra = set(json.load(fh)) - self.READ_BY_BUILDER - self.READ_BY_TOOLS
            self.assertFalse(extra, f"{f}: keys nothing reads: {sorted(extra)}")

    # which file reads each key (a quoted occurrence in that file)
    READERS = {"id": "build_house.py", "L": "build_house.py", "W": "build_house.py", "eave": "build_house.py", "ridge": "build_house.py",
               "ends": "build_house.py", "oh_eave": "build_house.py", "oh_verge": "build_house.py", "front": "../../unreal/sheet_house_rules.py",
               "plinth_m": "prep_sheets.py", "sheet_m": "build_house.py", "chimneys": "build_house.py", "trim": "build_house.py",
               "gain": "../../unreal/place_sheet_house.py", "sat": "../../unreal/place_sheet_house.py", "gain_tie": "measure_regions.py",
               "regions": "measure_regions.py", "openings": "prep_sheets.py", "relief_m": "../../unreal/sheet_house_maps.py"}

    def test_every_listed_key_is_read_by_its_named_file(self):
        self.assertEqual(set(self.READERS), self.READ_BY_BUILDER | self.READ_BY_TOOLS)
        for key, name in self.READERS.items():
            with open(os.path.join(HERE, "sheet_house", name), encoding="utf-8") as fh:
                self.assertIn(f'"{key}"', fh.read(), f"{key} in {name}")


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
