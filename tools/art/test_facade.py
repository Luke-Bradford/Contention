import unittest

import numpy as np

import facade_grid
from facade_spec import BALCONY, WINDOW, Facade, layout, paint_prompt


def lum_of(img) -> np.ndarray:
    return (np.asarray(img.convert("RGB"), dtype=np.float64) / 255.0) @ np.array([0.2126, 0.7152, 0.0722])


class Spec(unittest.TestCase):
    def setUp(self):
        self.s = Facade()

    def test_size(self):
        self.assertAlmostEqual(self.s.width, 16.0)
        self.assertAlmostEqual(self.s.height, 24.3)
        self.assertEqual(self.s.size_px(), (640, 972))

    def test_joints_are_interior(self):
        xs, ys = self.s.joints_px()
        w, h = self.s.size_px()
        self.assertEqual(len(xs), len(self.s.bays) - 1)
        self.assertEqual(len(ys), self.s.floors - 1)
        self.assertTrue(all(0 < x < w for x in xs) and all(0 < y < h for y in ys))

    def test_every_panel_has_one_opening_inside_it(self):
        ops = self.s.openings()
        self.assertEqual(len(ops), self.s.floors * len(self.s.bays))
        for o in ops:
            x0, x1 = o["bay"] * self.s.bay_w, (o["bay"] + 1) * self.s.bay_w
            z0, z1 = o["floor"] * self.s.floor_h, (o["floor"] + 1) * self.s.floor_h
            self.assertTrue(x0 < o["x0"] < o["x1"] < x1, o)
            self.assertTrue(z0 <= o["z0"] < o["z1"] < z1, o)
            self.assertEqual(o["kind"], self.s.bays[o["bay"]])

    def test_window_sits_on_its_sill(self):
        o = next(o for o in self.s.openings() if o["kind"] == WINDOW and o["floor"] == 2)
        self.assertAlmostEqual(o["z0"], 2 * self.s.floor_h + self.s.sill)
        b = next(o for o in self.s.openings() if o["kind"] == BALCONY and o["floor"] == 2)
        self.assertAlmostEqual(b["z0"], 2 * self.s.floor_h)  # loggias start at the floor

    def test_prompt_names_the_size(self):
        self.assertIn("640x972", paint_prompt(self.s))


class Grid(unittest.TestCase):
    """The layout image is the ideal painting: its own check must pass, and wrong specs must fail."""

    @classmethod
    def setUpClass(cls):
        cls.s = Facade()
        cls.lum = lum_of(layout(cls.s))
        cls.xs, cls.ys = cls.s.joints_px()

    def test_layout_matches_its_spec(self):
        r = facade_grid.check(self.lum, self.xs, self.ys, tol=3)
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(r["xs"]), len(self.xs))
        self.assertEqual(len(r["ys"]), len(self.ys))  # window heads and sills are not taken for joints

    def test_shifted_spec_fails(self):
        r = facade_grid.check(self.lum, [x + 40 for x in self.xs], self.ys, tol=3)
        self.assertFalse(r["ok"])
        self.assertGreater(r["err_x"], 3)

    def test_noise_does_not_break_detection(self):
        rng = np.random.default_rng(7)
        noisy = np.clip(self.lum + rng.normal(0, 0.02, self.lum.shape), 0, 1)
        self.assertTrue(facade_grid.check(noisy, self.xs, self.ys, tol=3)["ok"])

    def test_blank_image_has_no_joints(self):
        r = facade_grid.check(np.full_like(self.lum, 0.5), self.xs, self.ys, tol=3)
        self.assertFalse(r["ok"])
        self.assertEqual(r["err_x"], float("inf"))

    def test_peaks_merge_close_hits(self):
        score = np.zeros(100)
        score[[10, 12, 50]] = [0.9, 0.95, 0.8]
        self.assertEqual(facade_grid.peaks(score, min_gap=5, level=0.5), [12, 50])  # 10 merges into the stronger 12

    def test_peak_is_plateau_centre(self):
        score = np.zeros(60)
        score[20:25] = 0.9  # a 5 px joint line
        self.assertEqual(facade_grid.peaks(score, min_gap=10, level=0.5), [22])

    def test_plateau_with_inner_dip_keeps_its_centre(self):
        score = np.zeros(60)
        score[20:25] = [0.9, 0.95, 0.8, 0.9, 0.9]  # noise dips the middle of the line
        self.assertEqual(facade_grid.peaks(score, min_gap=10, level=0.5), [22])

    def test_asymmetric_plateau_centres_on_the_line_not_its_shoulder(self):
        score = np.zeros(60)
        score[20:25] = [0.9, 0.9, 0.9, 0.85, 0.5]  # 20..23 is the line (>= 80% of peak); 24 is a shoulder
        self.assertEqual(facade_grid.peaks(score, min_gap=10, level=0.5), [21])

    def test_line_wider_than_min_gap_is_one_hit_at_its_centre(self):
        score = np.zeros(80)
        score[20:40] = 0.9  # a 20 px line with min_gap 8 must not split into several joints
        self.assertEqual(facade_grid.peaks(score, min_gap=8, level=0.5), [29])

    def test_even_width_plateau_rounds_down(self):
        score = np.zeros(60)
        score[20:24] = 0.9
        self.assertEqual(facade_grid.peaks(score, min_gap=10, level=0.5), [21])


if __name__ == "__main__":
    unittest.main()
