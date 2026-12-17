"""Pure regression checks for the damage states and final film audit."""

from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cooling_clock import STEPS, TIMES, heat, ease, cloth, END, LAST
from cooling_movie import stage
from cooling_review import cab_window
from cooling_audio import fire, RATE
from cooling_review import FILES, page, coverage


class Cooling(TestCase):
    def test_opening(self):
        x = np.linspace(-3.9, 0.73, 128)
        original = np.column_stack([x, np.zeros_like(x), np.full_like(x, 3.25)])
        np.testing.assert_array_equal(cloth(original, 0)[0], original)
        samples = [cloth(original, i) for i in STEPS]
        fallen = np.stack([pos[:, 2] for pos, _ in samples])
        distance = np.stack([d for _, d in samples])
        self.assertLessEqual(np.diff(fallen, axis=0).max(), 0)
        self.assertLessEqual(np.diff(distance, axis=0).max(), 0)
        self.assertLess(distance[9, -1], 0)
        self.assertGreater(distance[9, 0], 0)
        self.assertGreater(np.ptp(fallen[-1]), 0.63)
        np.testing.assert_array_equal(distance[-1], distance[-3])
        for bad in (np.full_like(original, np.nan), original[:, :2]):
            with self.assertRaises(ValueError):
                cloth(bad, 0)

    def test_reject_drift(self):
        with self.assertRaises(ValueError):
            fire(8 * RATE + 1100)
        for bad in [TIMES[:-1], TIMES[::-1], (TIMES[1],) + TIMES[1:]]:
            with patch("cooling_movie.TIMES", bad), self.assertRaises(ValueError):
                stage(270)
        self.assertEqual(
            np.zeros((264, 6, 9))[cab_window(6, 9, 2, 7, 2)].shape, (264, 4, 4)
        )
        for y, x in [(1, 4), (4, 1), (4, 8), (5, 6)]:
            with self.assertRaises(ValueError):
                cab_window(6, 9, y, x, 2)

    def test_clock(self):
        self.assertEqual([stage(t) for t in TIMES], list(STEPS))
        self.assertEqual([stage(i) for i in (0, LAST, END - 1)], [0, 22, 22])
        self.assertEqual(END - LAST, 24)
        np.testing.assert_array_equal(heat(LAST), [0, 0, 0])
        self.assertTrue((heat(304) > 0.95).all())
        self.assertEqual(ease(22, 0, 2), 1)
        for f in (-1, END):
            with self.assertRaises(ValueError):
                stage(f)

    def test_representation(self):
        pins = {n: "1" * 64 for n in FILES}
        html = page(pins)
        self.assertIn(b"Back to Latest", html)
        self.assertNotIn(b"__MEDIA__", html)
        for name in FILES:
            self.assertIn(name.encode(), html)
            with self.assertRaises(ValueError):
                page({**pins, name: ""})
        with self.assertRaises(ValueError):
            page({})

    def test_smoke_outlives_fire(self):
        rows = [(f, int(f < 416), int(f < 456)) for f in range(234, END)]
        self.assertEqual(coverage(rows)["last_smoke_frame"], 455)
        for bad in (
            rows[:-1],
            rows[:5] + rows[6:],
            rows[:-1] + [(END - 1, 0, 1)],
            [(i, a, a) for i, a, b in rows],
        ):
            with self.assertRaises(ValueError):
                coverage(bad)
