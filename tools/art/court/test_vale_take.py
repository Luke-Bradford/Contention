"""Source-only controls for the combined comparison. No private art or engine."""

import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_take_bank import positions, bank, faces, ROWS, COLS, STEP
from vale_take_clock import state, selection, IGNITION, FALL
from vale_take_view import camera, shade
from vale_take_review import page, FILES, MOVIES, STOPS, fire_area
import re
from junction_clock import COUNT, CENTRE, ANGLE, BACK, LENS, FPS, trace
from junction_audio import N, RATE
from vale_take_sound import place, overlay


class Take(TestCase):
    def test_only_one_roof_fall_and_no_repair(self):
        self.assertEqual(list(selection(40, [], 5)), list(range(264)))
        self.assertEqual(selection(150, [0, 120, 263], 64), [0, 120, 263])
        self.assertEqual((FALL, IGNITION), (116, 188))
        self.assertEqual(
            [state(f) for f in range(COUNT)],
            ["intact"] * 104 + ["bay"] * 12 + ["open"] * 148,
        )
        self.assertEqual(
            [(r["departure"], r["contact"]) for r in trace()],
            [
                (24, 26),
                (28, 30),
                (33, 35),
                (41, 44),
                (53, 55),
                (69, 72),
                (78, 82),
                (100, 104),
                (126, 128),
                (143, 145),
                (158, 161),
            ],
        )
        for args in (
            (41, [], 5),
            (40, [], 65),
            (40, [], 0),
            (40, [-1], 5),
            (150, [264], 5),
            (150, [1, 1], 5),
            (150, [20, 0], 5),
            (40, [True], 1),
        ):
            with self.assertRaises(ValueError):
                selection(*args)

    def test_slope_remains_below_walk_and_closes_under_grass(self):
        x, y = positions()
        self.assertEqual(x.shape, (ROWS, COLS))
        np.testing.assert_allclose(np.diff(x, axis=1), STEP)
        np.testing.assert_allclose(np.diff(y, axis=0), STEP)
        q = faces()
        self.assertEqual(q.shape, ((ROWS - 1) * (COLS - 1), 4))
        self.assertEqual(q.min(), 0)
        self.assertEqual(q.max(), ROWS * COLS - 1)
        grass = np.ones_like(x) * 11.8
        road = np.zeros_like(x)
        walk = np.zeros_like(x, dtype=bool)
        walk[60:340, 5:20] = True
        road[walk] = grass[walk] + 0.318
        road[100:150, 21] = 11.87
        z = bank(grass, road, walk)
        self.assertGreater(np.min(z[65:330, 5:20] - grass[65:330, 5:20]), 0.26)
        self.assertTrue(np.all(z[road > 0] <= road[road > 0] - 0.023))
        self.assertGreater(np.min(z[200:210, 20]), 12.0)
        self.assertLess(np.max(z[:, 40:]), 11.8)
        self.assertLess(np.max(z[[0, -1]]), 11.8)
        self.assertLess(np.max(z[:, [0, -1]]), 11.8)
        grass[20, 12] = np.nan
        with self.assertRaises(ValueError):
            bank(grass, road, walk)

    def test_added_sounds_stay_on_clock_and_recede(self):
        voice = np.zeros((N, 2), dtype="<i2")
        bus = np.zeros_like(voice, dtype=float)
        with self.assertRaises(ValueError):
            overlay(voice, bus, 40)
        place(bus, 96, np.array([[8000.0, 6000.0]]))
        near = overlay(voice, bus, 40)
        far = overlay(voice, bus, 150)
        k = 96 * RATE // FPS
        self.assertFalse(near[:k].any() or near[k + 1 :].any())
        self.assertEqual(near[k, 0], 6500)
        self.assertGreater(far.max(), 0)
        self.assertLess(far.max(), near.max())
        for f in [-1, COUNT]:
            with self.assertRaises(ValueError):
                place(bus, f, np.zeros((8, 2)))
        with self.assertRaises(ValueError):
            overlay(voice, bus, 50)

    def test_terrain_pass_preserves_moving_and_lit_surfaces(self):
        neutral = np.full((3, 4, 3), 96, dtype="u1")
        current = neutral.copy()
        before = np.full((3, 4), 50.0, dtype="f")
        depth = before.copy()
        depth[1] = 49
        current[2, :, 1] = 210
        light = np.full(current.shape, 20, dtype="f")
        result = shade(current, depth, neutral, before, light)
        np.testing.assert_array_equal(result[0], current[0] + 20)
        np.testing.assert_array_equal(result[1:], current[1:])
        for delta, level in ((-500, 0), (500, 255)):
            light[:] = delta
            np.testing.assert_array_equal(
                shade(current, depth, neutral, before, light)[0], level
            )
        with self.assertRaises(ValueError):
            shade(current, depth[:1], neutral, before, light)

    def test_complete_player_and_same_cues_in_static_review(self):
        self.assertEqual(len(FILES), 31)
        pins = dict.fromkeys(FILES, "a" * 64)
        old = dict.fromkeys(MOVIES, "b" * 64)
        body = page(pins, old).decode("utf8")
        self.assertEqual(
            [int(f) for f in re.findall(r'data-stop="([0-9]+)"', body)],
            list(STOPS[:-1]),
        )
        self.assertEqual(body.count('href="index.html"'), 2)
        self.assertIn('href="junction.html"', body)
        self.assertNotIn("__MEDIA__", body)
        self.assertNotIn("__EARLIER__", body)
        for key in FILES:
            with self.assertRaises(ValueError):
                page({k: v for k, v in pins.items() if k != key}, old)
        with self.assertRaises(ValueError):
            page(pins, dict(old, invalid="a" * 64))
        with self.assertRaises(ValueError):
            page(pins | {"cover.webp": "wrong"}, old)

    def test_fire_needs_a_delayed_sustained_warm_area(self):
        frames = np.zeros((COUNT, 24, 24, 3), dtype="u1")
        frames[:, 0:4] = 255
        frames[:, 4:6] = [32, 64, 182]
        with self.assertRaises(ValueError):
            fire_area(frames)
        frames[IGNITION + 3, 10:15, 10:15] = [199, 88, 14]
        with self.assertRaises(ValueError):
            fire_area(frames)
        frames[IGNITION + 3 :, 10:15, 10:15] = [199, 88, 14]
        self.assertEqual(fire_area(frames), (IGNITION + 3, 25 / 576))
        with patch("vale_take_review.CAB", (126, 143, 158)):
            with self.assertRaisesRegex(ValueError, "flash windows"):
                fire_area(frames)
        flashes = [44, 128, 129, 145, 146, 161, 162]
        frames[flashes, 10:15, 10:15] = [199, 88, 14]
        self.assertEqual(fire_area(frames), (IGNITION + 3, 25 / 576))
        # A transient at any quiet time, including one frame beyond an
        # allowed flash, must fail even when the real fire still follows.
        for f in [0, 43, 45, 110, 127, 130, 144, 147, 160, 163, 170, 187]:
            extra = frames.copy()
            extra[f, 10:15, 10:15] = [199, 88, 14]
            with self.assertRaisesRegex(ValueError, "Early cab light"):
                fire_area(extra)
        late = frames.copy()
        late[IGNITION : IGNITION + 9] = 0
        with self.assertRaisesRegex(ValueError, "Missing or transient"):
            fire_area(late)

    def test_view_rejects_changed_lens_or_position(self):
        h = 150
        pos = np.array(CENTRE) + [BACK[h] * np.cos(ANGLE), BACK[h] * np.sin(ANGLE), h]
        transform = np.eye(4)
        transform[:3, 3] = pos
        rec = dict(
            height=h,
            eye=pos.tolist(),
            lens=LENS,
            matrix=transform.tolist(),
            sun=[0, 0, 1],
        )
        np.testing.assert_allclose(camera(rec, h)[0], pos)
        for change in (
            dict(height=40),
            dict(lens=LENS + 0.1),
            dict(eye=(pos + 1).tolist()),
            dict(matrix=np.zeros((4, 4)).tolist()),
            dict(sun=[0, 0, 0]),
        ):
            with self.assertRaises(ValueError):
                camera(rec | change, h)
