"""Pose lookup, binding and slope tests that do not need the Run 13 delivery."""

import math
from unittest import TestCase

import numpy as np

from ride_bake import pack, unpack, triangles, contact_mask
from ride_bind import bind, rest


class RunningGear(TestCase):
    def test_rigid_link_on_each_side(self):
        for sign, start in [(-1, 1), (1, 87)]:
            vertices = []
            for i in range(77):
                x, z, a = rest(i / 77)
                for f, y in ((-0.08, -0.2), (-0.08, 0.2), (0.08, -0.2)):
                    vertices.append((x + f * math.cos(a), sign * 1.49 + y, z + f * math.sin(a)))
            keys, x, z = bind("track_test", np.array(vertices))
            np.testing.assert_array_equal(keys, np.repeat(np.arange(start, start + 77), 3))
            np.testing.assert_allclose(x, 0.956 * np.tile([-0.08, -0.08, 0.08], 77))
            np.testing.assert_allclose(z, 0.0, atol=1e-9)

    def test_wheel_bind_does_not_share_the_sprocket(self):
        for sign, start in [(-1, 78), (1, 164)]:
            labels = ["roadwheel_r" + str(i) for i in range(1, 8)] + ["drive_r", "idler_r"]
            for i, name in enumerate(labels):
                k, _, _ = bind(name, np.array([[0.0, sign * 1.49, 0.5]]))
                self.assertEqual(k[0], start + i)

    def test_contact_removes_only_unsupported_marks(self):
        mask = bytes([0, 240, 180, 255, 255, 0, 0, 255, 0, 220, 80, 255, 1, 3, 4, 255])
        result = contact_mask(mask, bytes([0, 255, 128, 255]))
        self.assertEqual(result, bytes([255, 0, 0, 255, 255, 0, 0, 255, 127, 110, 40, 255, 1, 3, 4, 255]))
        with self.assertRaises(ValueError):
            contact_mask(mask, bytes(1))

    def test_texture_matches_shader(self):
        values = np.random.default_rng(123).uniform(-1.0, 1.0, (501, 172, 4))
        values[:, :, 0] *= 3.83
        pixels = pack(values)
        self.assertEqual(pixels.dtype, np.uint8)
        self.assertFalse(pixels[501:].any())
        self.assertFalse(pixels[:, 344:].any())
        np.testing.assert_allclose(values, unpack(pixels)[:501], atol=0.000062)
        for i, bone in ((0, 0), (500, 171), (37, 86)):
            # The material samples two normalized texels at level 0.
            hi, lo = pixels[i, bone * 2 : bone * 2 + 2] / 255.0
            actual = (hi * 256 + lo) / 257.0 * [8, 4, 2, 2] - [4, 1, 1, 1]
            np.testing.assert_allclose(values[i, bone], actual, atol=0.000062)
        for v in (float("nan"), 4.001):
            values[-1, -1, 0] = v
            with self.assertRaises(ValueError):
                pack(values)

    def test_surface_respects_the_mesh_diagonal(self):
        grid = np.zeros((41, 41))
        grid[0:2, 0:2] = [[1, 2], [3, 4]]
        x = np.array([329.0, 329.5, 330.5, 330.0])
        y = np.array([744.0, 745.5, 744.5, 745.0])
        np.testing.assert_allclose(triangles(grid, x, y), [1.0, 2.75, 2.25, 2.5])
        with self.assertRaises(ValueError):
            triangles(grid, x - 2, y)
