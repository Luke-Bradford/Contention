"""Projection, plate orientation and upload checks outside Unreal."""

import math
from pathlib import Path
import tempfile
import unittest

from PIL import Image
import numpy as np
from tread_sward import scatter

from tread_encode import encode, SIDE
from tread_grade import fit, on_mesh, pressure, scrub_contact, route_from


class SupportTests(unittest.TestCase):
    def test_continuous_trace(self):
        trace = "".join(f"{i} 352 775 0 4\n" for i in range(100, 601))
        self.assertEqual(len(route_from(trace)), 501)
        for bad in (
            "",
            trace[:-16],
            trace.replace("142 ", "143 "),
            trace.replace("775", "nan"),
            trace.replace("352", "720"),
            trace.replace("0 4", "0 0"),
        ):
            with self.assertRaises(ValueError):
                route_from(bad)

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


class GrassTests(unittest.TestCase):
    def test_ruts_and_crops(self):
        field = np.zeros((64, 64), dtype=np.uint8)
        verge = np.zeros((64, 64, 3), dtype=np.uint8)
        mix = np.zeros_like(field)
        verge[:, :, 0] = 147

        def patch():
            return scatter(368, 784, field, verge, mix)

        plants = patch()
        self.assertGreater(len(plants), 30)
        self.assertEqual(plants, patch())
        self.assertTrue(all(368 <= x < 384 and 784 <= y < 800 and 0 < h < 1 for _, x, y, _, h in plants))
        for k in (1, 2, 3):
            field.fill(k)
            self.assertFalse(patch())
        field.fill(0)
        for channel in (1, 2):
            verge[:, :, channel] = 80
            self.assertFalse(patch())
            verge[:, :, channel] = 0
        mix.fill(215)
        self.assertFalse(patch())

    def test_scrub_between_belts(self):
        poses = [(30.0, 10.0, math.pi / 2)]
        self.assertEqual(scrub_contact(30.0, 12.0, poses), (1.0, math.pi / 2))
        self.assertAlmostEqual(scrub_contact(32.28, 10.0, poses)[0], 0.5)
        self.assertEqual(scrub_contact(34.0, 14.0, poses)[0], 0.0)

    def test_contact_extent(self):
        data = bytearray([255, 0, 0, 255]) * 1024**2
        self.assertEqual(pressure(data, 355, 770), 0)
        i = 16 * (355 - 336) + 16 * 1024 * (770 - 752)
        data[4 * i] = 0
        self.assertGreater(pressure(data, 355, 770), 0.5)
        self.assertLess(pressure(data, 355, 770), 1)
        self.assertEqual(pressure(data, 355.5, 770), 0)
        self.assertEqual(pressure(data, 250, 980), 0)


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
