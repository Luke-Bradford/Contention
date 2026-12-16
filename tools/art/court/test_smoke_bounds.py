"""Source-only checks for the optional wreck trail cutout."""

from pathlib import Path
import sys
import json
from unittest import TestCase

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_bounds as b
from deck_fire import HERE


class Outline(TestCase):
    def test_all_subimages_keep_filter_support(self):
        alpha = np.zeros((4, 256, 256), "uint8")
        for mask, (y, x) in zip(
            alpha, [(67, 110), (154, 40), (82, 183), (209, 133)], strict=True
        ):
            mask[y, x] = 1
        polygon, triangles = b.outline(alpha)
        self.assertEqual(len(triangles), len(polygon) - 2)
        for y, x in zip(*np.nonzero(alpha.max(axis=0)), strict=True):
            for mip in [1, 2, 4]:
                centre = (np.array([x, y]) // mip + 0.5) * mip
                # Test the full bilinear support plus half a pixel, including
                # an almost transparent outlier unique to each of the tiles.
                probes = centre + np.array([[-1, -1], [1, -1], [-1, 1], [1, 1]]) * (
                    mip + 0.5
                )
                self.assertTrue(b.contains(polygon, probes / 256))
        self.assertFalse(b.contains(polygon, np.array([[0, 0]])))

    def test_fail_closed_on_bad_alpha(self):
        alpha = np.zeros((4, 256, 256), "uint8")
        alpha[1:, 121, 119] = 255
        with self.assertRaisesRegex(ValueError, "Empty"):
            b.outline(alpha)
        for y, x in [(0, 100), (255, 100), (110, 0), (110, 255)]:
            edge = alpha.copy()
            edge[0, y, x] = 1
            with self.assertRaisesRegex(ValueError, "guard"):
                b.outline(edge)
        for bad in [alpha[1:], alpha.astype("f")]:
            with self.assertRaises(ValueError):
                b.support(bad, 2)
        with self.assertRaises(ValueError):
            b.support(alpha, 8)

    def test_clipping_at_screen_borders(self):
        self.assertAlmostEqual(b.project(b.SQUARE, 500, 500, 20, 0.84), 400)
        for x, y in [(0, 0), (1920, 0), (0, 1080), (1920, 1080)]:
            self.assertAlmostEqual(b.project(b.SQUARE, x, y, 20, 0), 100)
        self.assertAlmostEqual(b.project(b.SQUARE, -15, 540, 20, 0), 0)
        self.assertAlmostEqual(b.project(b.SQUARE, 5, 540, 20, 0), 300)
        self.assertAlmostEqual(b.project(b.SQUARE, 960, 540, 5000, 0.2), 1920 * 1080)

    def test_handoff_topology_and_cost(self):
        r = json.loads((HERE / "smoke_bounds.json").read_bytes())
        kit = json.loads((HERE / "wreck_fire.json").read_bytes())
        self.assertEqual(r["texture"], kit["trail"]["texture"])
        self.assertEqual(r["sha256"], kit["sha256"][r["texture"]])
        for key in ["grid", "pivot_uv", "tile_px"]:
            self.assertEqual(r[key], kit["trail"][key])
        self.assertEqual(tuple(r["box_filter_steps"]), b.MIPS)
        pts = np.array(r["uv"])
        self.assertEqual(pts.shape, (12, 2))
        self.assertTrue(((pts > 0) & (pts < 1)).all())
        self.assertTrue(b.contains(pts, pts))
        self.assertEqual(r["triangles"], [[0, i, i + 1] for i in range(1, 11)])
        areas = [b.area(pts[t]) for t in r["triangles"]]
        self.assertGreater(min(areas), 0)
        self.assertAlmostEqual(sum(areas), b.area(pts))
        self.assertAlmostEqual(sum(areas), r["area_fraction"], places=6)
        self.assertEqual(set(r["trail_only_screen_percent"]), {"40", "150"})
        for row in r["trail_only_screen_percent"].values():
            for stat in ("mean", "p95"):
                self.assertGreater(row["outline"][stat], 0)
                self.assertLess(row["outline"][stat], 0.55 * row["quad"][stat])
