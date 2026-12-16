"""Public, synthetic checks for the volume handoff and release."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_draw import Court
from deck_fire import HEIGHT, WIDTH, HERE
import fire_volume as gas
import fire_ranges as limits
from fire_rays import Rays, axes
from fire_review import player, previous, motion, compare_motion
from fire_study import receiver


class VolumeKit(TestCase):
    def test_layout_and_grayscale_roundtrip(self):
        with TemporaryDirectory() as name:
            for kind in limits.ORDER:
                d, h, w = gas.shape(kind)
                frames = np.zeros((64, d, h, w), np.uint8)
                for i, z, value in [
                    (0, 0, 71),
                    (7, 16, 127),
                    (8, 9, 91),
                    (57, 12, 32),
                    (63, d - 1, 243),
                ]:
                    frames[i, z, 5, 12] = value
                a = gas.pack(frames)
                # Top-left origins in both grids. Read independently of unpack.
                for i, z, y, x in zip(*np.nonzero(frames), strict=True):
                    py = ((i // 8) * (d // 8) + z // 8) * h + y
                    px = ((i % 8) * 8 + z % 8) * w + x
                    self.assertEqual(a[py, px], frames[i, z, y, x])
                path = Path(name) / (kind + ".png")
                gas.png(path, a)
                with Image.open(path) as im:
                    self.assertEqual(im.mode, "L")
                    np.testing.assert_array_equal(
                        gas.unpack(np.array(im), kind), frames
                    )
                with self.assertRaises(ValueError):
                    gas.unpack(a[:-1], kind)

    def test_pre_roll_and_periodic_noise(self):
        a = np.full(gas.shape("crown"), 0.37)
        np.testing.assert_array_equal(gas.grade(a, 0), gas.grade(a, 64))
        for i in range(64):
            sources = list(gas.frame_sources(i))
            self.assertAlmostEqual(sum(w for _, w in sources), 1)
            self.assertTrue(all(1 <= j <= gas.NFRAME and w > 0 for j, w in sources))
        self.assertEqual(list(gas.frame_sources(0)), [(49, 1)])
        self.assertEqual(list(gas.frame_sources(63))[-1][0], 48)
        self.assertGreater(list(gas.frame_sources(63))[-1][1], 0.98)
        with self.assertRaises(ValueError):
            list(gas.frame_sources(-1))

    def test_isolation_and_static_field_rejected(self):
        a = np.zeros((64, *gas.shape("skirt")), np.uint8)
        a[:, 0, 6, 8] = 154
        with self.assertRaisesRegex(ValueError, "continuity"):
            gas.measure(a, "skirt")
        a[12, -1, 14, 7] = 1
        with self.assertRaisesRegex(ValueError, "perimeter"):
            gas.measure(a, "skirt")

    def test_limits_cover_every_bilinear_neighbour(self):
        plane = np.zeros((48, 56), np.uint8)
        self.assertEqual(limits.rectangle(plane), (0, 0, 0, 0))
        for y, x in [(0, 0), (10, 9), (47, 55)]:
            plane.fill(0)
            plane[y, x] = 1
            x0, y0, x1, y1 = limits.rectangle(plane)
            self.assertEqual(set(range(x0, x1)), {x - 1, x}.intersection(range(55)))
            self.assertEqual(set(range(y0, y1)), {y - 1, y}.intersection(range(47)))

    def test_byte_limits_and_first_cell(self):
        plane = np.zeros((256, 256), np.uint8)
        plane[0, 0] = 1
        self.assertEqual(limits.rectangle(plane), (0, 0, 1, 1))
        plane[-1, -1] = 1
        self.assertEqual(limits.rectangle(plane), (0, 0, 255, 255))
        for h, w in ((1, 3), (2, 1), (257, 2), (2, 257)):
            with self.assertRaisesRegex(ValueError, "byte layout"):
                limits.rectangle(np.zeros((h, w), np.uint8))
            with patch.dict(gas.SETS, {"crown": ((2 * w, 2 * h, 136), 0.034, [])}):
                with self.assertRaisesRegex(ValueError, "byte layout"):
                    Rays(None, np.zeros(3), "crown", 1.0, 0.0)

    def test_range_sheet_orientation(self):
        fields = {k: np.zeros((64, *gas.shape(k)), np.uint8) for k in limits.ORDER}
        fields["skirt"][21, 17, 4, 9] = 1
        fields["crown"][52, 63, 8, 8] = 255
        sheet = limits.pack(fields)
        self.assertEqual(sheet.shape, (104, 64, 4))
        self.assertEqual(sheet[64 + 17, 21].tolist(), [8, 3, 10, 5])
        self.assertEqual(sheet[63, 52].tolist(), [7, 7, 9, 9])


class Optics(TestCase):
    @staticmethod
    def camera():
        c = Court.__new__(Court)
        c.eye = np.array([0.0, 0.0, 10.0])
        c.right, c.up, c.back = np.eye(3)
        c.focal = 100.0
        c.depth = np.full((HEIGHT, WIDTH), 10.0, np.float32)
        return c

    def test_near_wall_occludes_exactly(self):
        c = self.camera()
        c.depth[:, : WIDTH // 2] = 2.0
        ray = Rays(c, np.zeros(3), "crown", 1.0, 0.0)
        frame = np.zeros(gas.shape("crown"), np.uint8)
        frame[:-4, 10:33, 12:42] = 255
        field = ray.field(frame, 1.0, 2)
        total = ray.integrate(field)
        count = ray.samples
        bounded = ray.integrate(field, np.array([limits.rectangle(s) for s in frame]))
        self.assertLess(ray.samples, count)
        np.testing.assert_array_equal(total, bounded)
        self.assertFalse(bounded[ray.region[1] < WIDTH // 2].any())
        self.assertTrue(bounded[..., 3].max() > 0.9)
        self.assertTrue(np.all(bounded[..., 3] <= 1))

    def test_wet_front_and_mirror(self):
        c = self.camera()
        c.xy = np.array([[0.0, 0.0, 0.0], [18.0, 0.0, 0.0]])
        c.reflected = np.array([[0.0, 0.0, 1.0], [0.0, 0.0, 1.0]])

        def wet(xy):
            return np.zeros(xy.shape[:2]), np.ones(xy.shape[:2])

        # Use the authored contact to check timing.
        p = np.array([502.65, 583.34, 0.0])
        c.xy += p
        ray = Rays(c, p, "skirt", 1, 0, wet, True)
        frame = np.full(gas.shape("skirt"), 255, np.uint8)
        self.assertFalse(ray.field(frame, 1.0, 0.5).any())
        lit = ray.integrate(ray.field(frame, 1.0, 3))
        self.assertGreater(lit[0, 3], 0.8)
        self.assertFalse(lit[1].any())
        frame.fill(0)
        self.assertFalse(ray.field(frame, 1.0, 3).any())
        with self.assertRaises(ValueError):
            Rays(c, p, "skirt", 1, 0, None, True)

    def test_bad_road_and_view(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            receiver(np.zeros((256, 256, 4)))(np.zeros((2, 2, 2)))
        for a in (0, 0.31, 1.18):
            np.testing.assert_allclose(axes(a) @ axes(a).T, np.eye(2), atol=1e-6)
        with self.assertRaisesRegex(ValueError, "sampling"):
            Rays(self.camera(), np.zeros(3), "crown", 1.0, 0.0, stride=0)

    def test_fire_motion_needs_visible_change_and_size(self):
        a = np.zeros((72, 10, 10, 3), np.uint8)
        a[:, :, :6] = (245, 180, 41)
        static = motion(a)
        self.assertEqual(static, (60.0, 1.0))
        with self.assertRaises(ValueError):
            compare_motion(static, static)
        with self.assertRaises(ValueError):
            compare_motion(static, (14.0, 0.45))
        for i in range(72):
            if i // 8 % 2:
                a[i] = np.roll(a[i], 2, axis=1)
        moving = motion(a)
        self.assertEqual(moving, (60.0, 0.5))
        compare_motion(static, moving)
        a[-1] = 0
        with self.assertRaisesRegex(ValueError, "vanished"):
            motion(a)

    def test_player_pins_both_versions(self):
        rec = json.loads((HERE / "fire_review.json").read_bytes())
        html = player(rec["media"])
        self.assertEqual(sha256(html).hexdigest(), rec["html"])
        for pins in (rec["media"], previous()):
            for pin in pins.values():
                self.assertEqual(html.count(pin.encode()), 1)
        with self.assertRaises(ValueError):
            player({})
