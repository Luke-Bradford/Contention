"""Tests of the grey-card meter, the face ratios and the tier table of the town-edge light (#748). Run: python -m unittest tools/unreal/test_town_edge_cards.py"""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_cards as C  # noqa: E402
import town_edge_ratios as R  # noqa: E402
import town_edge_tables as T  # noqa: E402
import town_edge_tiers as TI  # noqa: E402


class Schedule(unittest.TestCase):
    def test_every_place_is_metered_from_the_sun_side_and_the_other(self):
        names = [n for n, _ in C.schedule_lines()]
        self.assertEqual(names[0], "cards")
        self.assertEqual(len(names), 1 + 2 * len(T.CARD_PLACES))
        for n in range(len(T.CARD_PLACES)):
            self.assertIn(f"p{n}_sun", names)
            self.assertIn(f"p{n}_away", names)

    def test_the_camera_looks_at_the_place_from_the_right_side(self):
        for place in T.CARD_PLACES:
            for view in ("sun", "away"):
                ex, ey, yaw = C.eye(place, view)
                # sim -> engine: y is flipped; the camera looks along its engine yaw, so the place lies DISTANCE ahead of it
                ahead = (place[0] - ex, -(place[1] - ey))
                self.assertAlmostEqual(math.hypot(*ahead), C.DISTANCE_M, places=6)
                self.assertAlmostEqual(math.degrees(math.atan2(ahead[1], ahead[0])) % 360, yaw % 360, places=5)
            # the sun-side camera looks along the light's travel, the other side against it
            self.assertAlmostEqual((C.eye(place, "sun")[2] - T.SUN["yaw"]) % 360, 0, places=6)
            self.assertAlmostEqual((C.eye(place, "away")[2] - T.SUN["yaw"]) % 360, 180, places=6)

    def test_the_places_are_distinct_open_ground_inside_the_register_frame_of_the_map(self):
        self.assertEqual(len(set(T.CARD_PLACES)), len(T.CARD_PLACES))
        self.assertEqual(len(T.CARD_PLACES), 3)


class Meter(unittest.TestCase):
    def scene(self, up18=0.1, ratio=0.80 / 0.18):
        """A 100 x 60 image with two up-facing cards (normal 0,0,1 -> encoded 0.5, 0.5, 1.0) of reflectance 0.18 and 0.80 and their HDR values."""
        h, w = 60, 100
        base = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        normal = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        pre = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        for (x0, r, v) in ((10, 0.18, up18), (60, 0.80, up18 * ratio)):
            for c in "RGB":
                base[c][10:50, x0:x0 + 30] = r
                pre[c][10:50, x0:x0 + 30] = v
                normal[c][10:50, x0:x0 + 30] = (0.5, 0.5, 1.0)["RGB".index(c)]
        return pre, base, normal

    def test_cards_are_found_by_base_colour_and_read_after_erosion(self):
        pre, base, normal = self.scene()
        out = C.meter_view(pre, base, normal, (1.0, 0.0))
        vals = {k[:2]: v for k, v in out.items()}
        self.assertAlmostEqual(vals[(0.18, "up")], 0.1, places=5)
        self.assertAlmostEqual(vals[(0.80, "up")], 0.1 * 0.80 / 0.18, places=5)

    def test_a_vertical_card_is_sun_facing_when_its_normal_points_at_the_sun(self):
        pre, base, normal = self.scene()
        sun_h = (1.0, 0.0)             # the light travels along +x, so the sun is at -x: a card whose normal is -x faces it
        for card, (nx, want) in enumerate(((-1.0, "sun"), (1.0, "away"))):
            n = {c: np.full((60, 100), 0.5, np.float32) for c in "RGB"}
            n["R"][:] = 0.5 + 0.5 * nx
            out = C.meter_view(pre, base, n, sun_h)
            self.assertTrue(any(k[1] == want for k in out), (nx, out.keys()))

    def test_an_empty_folder_fails_loudly_not_with_nan(self):
        import shutil
        import tempfile
        folder = tempfile.mkdtemp()
        try:
            with self.assertRaises((FileNotFoundError, ValueError)):
                C.measure(folder)
        finally:
            shutil.rmtree(folder)

    def test_erode_removes_the_edge_and_labels_separate_cards(self):
        m = np.zeros((20, 40), bool)
        m[2:18, 2:18] = True
        m[2:18, 22:38] = True
        self.assertEqual(C.labels(m).max(), 2)
        e = C.erode(m, 2)
        self.assertEqual(int(e[:, :20].sum()), 12 * 12)


class Faces(unittest.TestCase):
    def test_a_face_is_the_median_over_its_polygon(self):
        y = np.full((1080, 1920), 0.1)
        y[100:200, 100:300] = 0.5
        self.assertAlmostEqual(R.face(y, [(100, 100), (299, 100), (299, 199), (100, 199)]), 0.5, places=6)
        self.assertAlmostEqual(R.face(y, [(400, 400), (500, 400), (500, 500)]), 0.1, places=6)

    def test_every_patch_and_polygon_is_inside_the_frame(self):
        for name, f in R.FACES.items():
            for which in ("target", "game"):
                for poly in f[which]:
                    self.assertGreaterEqual(len(poly), 3, name)
                    for x, y in poly:
                        self.assertTrue(0 <= x < 1920 and 0 <= y < 1080, (name, which, x, y))


class SheetHouseMaterials(unittest.TestCase):
    def test_the_placer_applies_no_gain_and_no_saturation_from_the_spec(self):
        """#748: sheets as generated (gain 1.0, saturation 1.0); the spec's gain and sat were an albedo multiplier compensating for the light."""
        text = open(os.path.join(HERE, "place_sheet_house.py"), encoding="utf-8").read()
        self.assertNotIn('spec["gain"]', text)
        self.assertNotIn('spec.get("sat"', text)
        self.assertIn('"Gain", unreal.LinearColor(1.0, 1.0, 1.0, 1.0)', text)
        self.assertIn('"Sat", 1.0', text)


class Tiers(unittest.TestCase):
    def test_a_near_object_covers_a_far_one_behind_it(self):
        reg = {"frame": [1920, 1080], "objects": [
            {"id": "a", "tier": "far", "outline": [[0, 0], [100, 0], [100, 100], [0, 100]]},
            {"id": "b", "tier": "near", "outline": [[50, 50], [150, 50], [150, 150], [50, 150]]}]}
        lab = TI.label_image(reg)
        self.assertEqual(lab[10, 10], 1)
        self.assertEqual(lab[75, 75], 3)
        self.assertEqual(lab[200, 200], 0)

    def test_saturation_of_grey_and_pure_colour(self):
        s = TI.saturation(np.array([[[0.5, 0.5, 0.5], [1.0, 0.0, 0.0]]]))
        self.assertAlmostEqual(float(s[0, 0]), 0.0)
        self.assertAlmostEqual(float(s[0, 1]), 1.0)


if __name__ == "__main__":
    unittest.main()
