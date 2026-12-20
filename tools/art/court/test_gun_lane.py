"""Check the metric relief and the quiet edges of the optional west-lane overlay."""

import json
from pathlib import Path
from unittest import TestCase

import numpy as np
from gun_lane import cut, RATE, SPAN, X, Y, verge
from vale_edges import path


class Lane(TestCase):
    def test_cross_section(self):
        world = json.loads((Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes())
        line, = (t["line"] for t in world["terrain"] if t["id"] == "west_lane")
        y = Y + (np.arange(SPAN * RATE)[:, None] + .5) / RATE
        x = np.array([X, 325, 370, 410, X + SPAN]) + .5 / RATE
        pixels = cut(x, y, line)
        self.assertTrue(np.isfinite(pixels).all())
        for border in (pixels[:, 0], pixels[:, -1], pixels[0], pixels[-1]):
            self.assertTrue((border == (128, 0, 0)).all())
        self.assertGreater(pixels[:, 2, 1].max(), 150)
        points, normal = path(line, .57)
        p = points[:, 0] > X - 8
        # A dry spot or clod can interrupt the cut. Measure the mean
        # profile on the normal over a four-metre length, at three bends.
        for east in x[1:-1]:
            strip = (points[:, 0] >= east - 2) & (points[:, 0] <= east + 2) & p
            d = np.linspace(-2.5, 2.5, 81)
            u, v = (points[strip, None, :] + d[None, :, None] * normal[strip, None, :]).T
            heights = cut(u, v, line)[:, :, 0].mean(axis=1)
            for side in (-1, 1):
                belt = (d * side > .57) & (d * side < 1.05)
                self.assertLess(heights[belt].min(), 105)
                self.assertGreater(heights[(d * side > .94) & (d * side < 1.32)].max(), 132)
            self.assertGreater(heights[40], 111)
        plants = verge(line)
        self.assertEqual(plants, verge(line))
        self.assertGreater(len(plants), 100)
        for k, a, b, _, w, h in plants:
            self.assertTrue(k in range(4) and X < a < X + SPAN and Y < b < Y + SPAN and 0 < h <= .44 * (3.43 - 1.11) and .41 <= w <= .84)
        with self.assertRaisesRegex(ValueError, "eastbound"):
            cut(x, y, line[:-1])
