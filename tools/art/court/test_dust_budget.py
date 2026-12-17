"""Recompute both projected area comparisons without Blender or private art."""

import hashlib
import json
from pathlib import Path
import sys
from unittest import TestCase
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dust_budget import (
    burst,
    clipped_area,
    expand,
    FULL,
    project,
    replay,
    render,
    support,
    verify_projection,
    HERE,
    PIN,
    CUES,
    SIZE,
)


class Budget(TestCase):
    def test_zero_or_single_texel_and_oblique_filtering(self):
        a = np.zeros((64, 64, 4), "u1")
        self.assertIsNone(expand(support(a)[:4], [0, 0, 1], 0))
        a[18, 27, 1] = 1
        a[2, 61, 3] = 255
        b = support(a)
        self.assertEqual(b, [0] * 4 + [27, 18, 28, 19] + [0] * 4 + [61, 2, 62, 3])
        for d in ([0, 0, 1], [4, -6, 3], [-4, 6, 3], [1, 1, 12]):
            verify_projection(a, b, np.array(d))
            box = expand(b[-4:], d, 3)
            self.assertTrue((box[0] >= FULL[0]).all() and (box[1] <= FULL[1]).all())
        with self.assertRaises(ValueError):
            verify_projection(a, [0] * 16, np.array([0, 0, 1]))
        with self.assertRaises(ValueError):
            expand(b[4:8], [0, 0, 0], 1)
        a[0, 3, 1] = 1
        with self.assertRaises(ValueError):
            support(a)

    def test_clip_each_side_and_opposite_winding(self):
        w, h = SIZE
        for x, y, expected in [
            (-2, 0, 18),
            (w - 2, h - 2, 4),
            (w, 0, 0),
            (0, -1, 25),
            (0, 0, 30),
        ]:
            rect = np.array([[x, y], [x + 5, y], [x + 5, y + 6], [x, y + 6]], float)
            self.assertAlmostEqual(clipped_area(rect), expected)
            self.assertAlmostEqual(clipped_area(rect[::-1]), expected)
        self.assertAlmostEqual(
            clipped_area(np.array([[-1, -1], [3, -1], [-1, 3.0]])), 2
        )

    def test_packed_support_matches_selected_filenames_and_sizes(self):
        record = json.loads((HERE / "dust_budget.json").read_bytes())
        self.assertEqual(json.loads(render(record)), record)
        base = json.loads((HERE / PIN).read_bytes())
        self.assertEqual(record["order"], list(CUES))
        raw = []
        for asset in base["assets"]:
            name = asset["cue"]
            self.assertEqual(
                record["source_sha256"][name], asset["sha256"][name + "_far.png"]
            )
            rows = record["boxes"][name]
            self.assertEqual(np.shape(rows), (64, 16))
            self.assertEqual(rows[0] + rows[-1], [0] * 32)
            raw.extend(v for row in rows for v in row)
        self.assertEqual(len(raw), 2048)
        self.assertEqual(hashlib.sha256(bytes(raw)).hexdigest(), record["u8_sha256"])

    def test_single_and_thirty_at_both_heights(self):
        record = json.loads((HERE / "dust_budget.json").read_bytes())
        several = burst()
        self.assertEqual(len({tuple(pt) for name, pt in several}), 30)
        self.assertEqual(sum(name == "road" for name, pt in several), 15)
        for height in ("40", "150"):
            v = replay(record["camera"][height])
            self.assertAlmostEqual(v.eye[2] - 11.8, int(height), places=4)
            for name, case in (
                ("road", [("road", v.points[0])]),
                ("verge", [("verge", v.points[1])]),
                ("thirty", several),
            ):
                result = project(v, record["boxes"], case)
                self.assertEqual(result, record["area"][height][name])
                self.assertGreater(result["saving_percent"], 0)
