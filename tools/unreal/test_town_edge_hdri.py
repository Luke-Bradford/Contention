"""Tests of the sky preparation and the probe sphere of the TownEdge light (#754). Run: python -m unittest tools/unreal/test_town_edge_hdri.py"""
import math
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_hdri as H  # noqa: E402
import town_edge_probe as P  # noqa: E402
import town_edge_tables as T  # noqa: E402


def sky_with_sun(h=128, w=256, row=40, col=100):
    """A dim, smooth sky with one very bright small sun and a wide glow around it."""
    rgb = np.full((h, w, 3), 1.0, np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot(yy - row, (xx - col) * 0.7)
    rgb += (400.0 * np.exp(-r / 2.0))[..., None]
    return rgb


class Radiance(unittest.TestCase):
    def test_a_written_file_reads_back_within_the_format_precision(self):
        rng = np.random.default_rng(1)
        img = (rng.random((16, 64, 3)) ** 3 * 50).astype(np.float32)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.hdr")
            H.write_hdr(path, img)
            back = H.read_hdr(path)
        self.assertLess(float(np.max(np.abs(img - back).max(-1) / img.max(-1))), 0.01)      # RGBE: 8-bit mantissa shared by the three channels


class Sun(unittest.TestCase):
    def test_the_brightest_pixel_is_the_sun_and_its_direction_is_read_off_the_row_and_column(self):
        y, x, el, az = H.find_sun(sky_with_sun(row=40, col=100))
        self.assertEqual((y, x), (40, 100))
        self.assertAlmostEqual(el, 90.0 - 40.5 / 128 * 180.0, places=6)
        self.assertAlmostEqual(az, 100.5 / 256 * 360.0, places=6)

    def test_removing_the_sun_fills_the_disc_with_one_colour_and_reports_what_it_took(self):
        sky = sky_with_sun()
        out, irradiance = H.remove_sun(sky, 6.0)
        self.assertGreater(irradiance, 0.0)
        y0, x0, _, _ = H.find_sun(sky)
        d, _ = H.directions(*sky.shape[:2])
        ang = np.degrees(np.arccos(np.clip(d @ d[y0, x0], -1, 1)))
        inside = ang < 6.0
        self.assertTrue(np.allclose(out[inside], out[inside][0]))              # one fill colour: no disc, no hole
        self.assertLess(float(out.max()), float(sky.max()) / 5.0)          # the sun's peak is gone
        self.assertTrue(np.array_equal(out[~inside], sky[~inside]))            # the sky beyond the radius is untouched

    def test_a_bigger_radius_takes_out_at_least_as_much_of_the_glow(self):
        sky = sky_with_sun()
        self.assertGreaterEqual(H.remove_sun(sky, 12.0)[1], H.remove_sun(sky, 3.0)[1])


class Turn(unittest.TestCase):
    def test_turning_moves_the_sun_by_the_asked_azimuth(self):
        sky = sky_with_sun(w=360)
        _, _, _, az0 = H.find_sun(sky)
        _, _, _, az1 = H.find_sun(H.turn(sky, 25.0))
        self.assertAlmostEqual((az1 - az0) % 360.0, 25.0, places=6)

    def test_a_turn_by_a_full_circle_changes_nothing(self):
        sky = sky_with_sun(w=360)
        self.assertTrue(np.array_equal(H.turn(sky, 360.0), sky))


class Probe(unittest.TestCase):
    def test_the_two_probe_views_look_along_and_against_the_light_at_the_sphere(self):
        sx, sy = P.sphere_sim(T.CARD_PLACES[0])
        views = dict(P.schedule_lines())
        self.assertEqual(set(views), {"sun", "away"})
        for name, line in views.items():
            x, y, _h, _pitch, yaw, _fov = [float(v) for v in line.split()[1:]]
            ahead = (sx - x, -(sy - y))                                         # sim -> engine: y flips
            self.assertAlmostEqual(math.hypot(*ahead), P.DISTANCE_M, places=2)
            self.assertAlmostEqual(math.degrees(math.atan2(ahead[1], ahead[0])) % 360.0, yaw % 360.0, places=1)
        self.assertAlmostEqual((float(views["sun"].split()[5]) - T.SUN["yaw"]) % 360.0, 0.0, places=6)

    def test_the_sphere_stands_ten_and_a_half_metres_across_the_sun_line_from_the_place(self):
        place = T.CARD_PLACES[0]
        sx, sy = P.sphere_sim(place)
        self.assertAlmostEqual(math.hypot(sx - place[0], sy - place[1]), 10.5, places=6)
        yaw = math.radians(T.SUN["yaw"])
        along = (sx - place[0]) * math.cos(yaw) + -(sy - place[1]) * math.sin(yaw)   # engine components of the offset
        self.assertAlmostEqual(along, 0.0, places=6)


class Arms(unittest.TestCase):
    def test_every_arm_has_a_sun_a_sky_and_the_same_rig_keys_the_console_takes(self):
        for name, arm in T.ARMS.items():
            self.assertEqual(set(arm), {"sun", "sky", "light"}, name)
            self.assertEqual(arm["sun"]["yaw"], 151.8, name)               # the measured direction, in every arm
            for key in ("ev", "angle", "sky", "fog", "tintg", "tintb", "fogr", "fogg", "fogb", "aerial"):
                self.assertIn(key, arm["light"], f"{name}: {key}")

    def test_the_level_carries_748_until_a_run_asks_for_another_arm(self):
        self.assertEqual(T.ACTIVE, os.environ.get("TOWN_EDGE_ARM", "748"))
        if "TOWN_EDGE_ARM" not in os.environ:
            self.assertEqual(T.LIGHT["sky"], 18.0)

    def test_the_haze_and_hdri_arms_keep_the_sky_light_multiplier_at_one(self):
        for name in ("haze", "hdri"):
            self.assertEqual(T.ARMS[name]["light"]["sky"], 1.0, name)
            self.assertEqual((T.ARMS[name]["light"]["tintg"], T.ARMS[name]["light"]["tintb"]), (1.0, 1.0), name)

    def test_only_the_haze_arm_names_aerosol_and_it_reaches_the_console_line(self):
        self.assertNotIn("mie", T.ARMS["hdri"]["light"])
        line = " ".join(f"{k}={v:g}" for k, v in T.ARMS["haze"]["light"].items())
        for key in ("mie=0.53", "mieabs=0.059", "mieaniso=0.7"):
            self.assertIn(key, line)
        self.assertTrue(T.ARMS["hdri"]["sky"]["cubemap"].startswith("/Game/"))


class ShadeColour(unittest.TestCase):
    def test_the_card_meter_reads_the_colour_channels_for_the_blue_to_red_gate(self):
        import town_edge_cards as C
        h, w = 60, 100
        base = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        normal = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        pre = {c: np.zeros((h, w), np.float32) for c in "RGB"}
        for c, v in zip("RGB", (0.040, 0.044, 0.050)):
            base[c][10:50, 10:40] = 0.18
            pre[c][10:50, 10:40] = v
            normal[c][10:50, 10:40] = (0.5, 0.5, 1.0)["RGB".index(c)]
        rgb = {}
        C.meter_view(pre, base, normal, (1.0, 0.0), rgb)
        (key, value), = rgb.items()
        self.assertEqual(key[:2], (0.18, "up"))
        self.assertAlmostEqual(value[2] / value[0], 1.25, places=5)

    def test_no_away_card_and_a_zero_red_card_each_fail_with_a_message(self):
        import town_edge_cards as C
        with self.assertRaisesRegex(ValueError, "no away-facing"):
            C.shade_colour([])
        with self.assertRaisesRegex(ValueError, "no red value"):
            C.shade_colour([(0.0, 0.01, 0.02)])
        shade, br = C.shade_colour([(0.04, 0.05, 0.06), (0.05, 0.05, 0.05)])
        self.assertAlmostEqual(br, 0.055 / 0.045, places=6)

    def test_a_sky_file_cut_at_any_point_raises_a_value_error_naming_it(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.hdr")
            H.write_hdr(path, np.ones((8, 16, 3), np.float32))
            data = open(path, "rb").read()
            for keep in (len(data) // 2, len(data) - 3, 60):          # inside a scanline body, inside the last one, inside the header
                open(path, "wb").write(data[:keep])
                with self.assertRaisesRegex(ValueError, "t.hdr"):
                    H.read_hdr(path)


if __name__ == "__main__":
    unittest.main()
