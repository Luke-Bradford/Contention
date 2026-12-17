import unittest

import numpy as np

from duel_mix import STEP, measure, plan


def line(frame, text):
    return f"[2026.12.17-11.21.00:016][{frame % 1000:3d}]LogTemp: Display: {text}\n"


def fixture():
    log = line(982, "-ContentionAt 17.0 s: Court.Mix 90 Fight40")
    log += line(982, "CourtMix begin frame=1982 count=90")
    log += line(1012, "-ContentionAt 18.0 s: Contention.CaptureBurst 30 Fight40")
    for i in range(30):
        log += line(1012 + i, f'Tracing Screenshot "frame_{i:02d}" taken with size: 1920 x 1080')
    return log + line(1071, "CourtMix end frame=2071 channels=2 rate=48000 samples=288256")


class TestDuelMix(unittest.TestCase):
    def test_clock_wrap_and_preroll(self):
        timing = plan(fixture(), "Fight40")
        self.assertEqual(timing["skip"], 30)
        self.assertEqual(timing["error_samples"], 128)
        samples = np.zeros(timing["floats"], dtype=np.float32)
        samples[0] = 2
        samples[-1] = 2
        samples[2 * 42 * STEP + 1] = -0.75
        info = measure(samples, timing)
        self.assertEqual(info["peak_frame"], 12)
        self.assertEqual(info["peak"], 0.75)
        self.assertEqual(info["clipped"], 0)

    def test_missing_or_mismatched_frames(self):
        for bad in [
            fixture().replace("frame_07", "frame_08"),
            fixture().replace("[ 19]", "[ 18]"),
            fixture().replace("frame=2071", "frame=2072"),
            fixture().replace("90 Fight40", "90 Fight150"),
            fixture().replace("samples=288256", "samples=276000"),
            fixture().replace("rate=48000", "rate=44100"),
            fixture().replace("channels=2", "channels=1"),
            fixture() + fixture(),
        ]:
            with self.assertRaises(ValueError):
                plan(bad, "Fight40")

    def test_reject_truncated_silent_or_invalid_audio(self):
        timing = plan(fixture(), "Fight40")
        samples = np.zeros(timing["floats"], dtype=np.float32)
        samples[0] = 1
        with self.assertRaisesRegex(ValueError, "Silent"):
            measure(samples, timing)
        with self.assertRaisesRegex(ValueError, "Truncated"):
            measure(samples[:-2], timing)
        samples[-1] = np.nan
        with self.assertRaisesRegex(ValueError, "invalid"):
            measure(samples, timing)
