"""Projection, plate orientation and upload checks outside Unreal."""

import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from tread_encode import encode, SIDE
from tread_grade import fit, on_mesh


class SupportTests(unittest.TestCase):
    def test_triangle_diagonal(self):
        def ridge(x, y):
            return 2 if (x, y) in ((191, 640), (193, 642)) else 0

        self.assertEqual(on_mesh(ridge, 192, 641), 2)
        self.assertEqual(on_mesh(ridge, 192.5, 640.5), 1)
        self.assertEqual(on_mesh(ridge, 191.5, 641.5), 1)
        self.assertEqual(on_mesh(ridge, 193, 640), 0)

    def test_hull_turret_share_plane(self):
        def hill(x, y):
            return 0.08 * x - 0.12 * y + 31

        for h in (0.0, 0.37, 2.0, -2.7):
            seat = fit(lambda x, y: on_mesh(hill, x, y), 365.0, 791.0, h)
            self.assertAlmostEqual(seat.height, hill(365, 791))
            self.assertAlmostEqual(seat.east_slope, 0.08)
            self.assertAlmostEqual(seat.north_slope, -0.12)
            self.assertAlmostEqual(seat.low, 0)
            self.assertAlmostEqual(seat.high, 0)
            for turn in (h, h + 1.5):
                yaw, pitch, roll = map(math.radians, seat.rotation(turn))
                self.assertAlmostEqual(yaw, -turn)
                self.assertAlmostEqual(math.tan(pitch), 0.08 * math.cos(turn) - 0.12 * math.sin(turn))
                self.assertAlmostEqual(
                    math.tan(roll) / math.cos(pitch), -0.08 * math.sin(turn) - 0.12 * math.cos(turn)
                )


class WindowTests(unittest.TestCase):
    def test_channels_and_order(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            rgba = bytearray([255, 0, 0, 255]) * SIDE**2
            i = (SIDE * 78 + 99) * 4
            rgba[i : i + 3] = bytes([15, 40, 22])
            (folder / "mask.rgba").write_bytes(rgba)
            encode(folder)
            with Image.open(folder / "Tread.png") as im:
                self.assertEqual(im.getpixel((99, 78)), (15, 40, 22))
                self.assertEqual(im.getpixel((78, 99)), (255, 0, 0))
            with self.assertRaises(FileExistsError):
                encode(folder)

    def test_invalid_window_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)

            def fails(b):
                (folder / "mask.rgba").write_bytes(b)
                with self.assertRaises(ValueError):
                    encode(folder)
                self.assertFalse((folder / "Tread.png").exists())

            rgba = bytearray([255, 0, 0, 255]) * SIDE**2
            fails(rgba)
            fails(rgba[:-1])
            rgba[SIDE * 5 + 4] = 16
            rgba[-4] = 22
            fails(rgba)
            rgba[-4] = 255
            rgba[3] = 0
            fails(rgba)
