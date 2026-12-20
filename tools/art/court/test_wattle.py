"""Validate the installation boundary and the visible shape of each Vale hedge."""

from pathlib import Path
import json
import unittest

import numpy as np

from vale_thorn import cut, hedge
from wattle import breach, section
from wattle_row import row as study_row


class WattleTests(unittest.TestCase):
    def test_only_gap_changes_in_comparison(self):
        original, standing, broken = (list(study_row(state)) for state in ("Original", "Standing", "Cut"))
        self.assertEqual(len(original), 32)
        self.assertEqual(standing, original)
        changed = [i for i, (a, b) in enumerate(zip(standing, broken, strict=True)) if a != b]
        self.assertEqual(changed, [16, 17, 18])
        for i in changed:
            key, x, y, depth, scale, yaw = broken[i]
            self.assertEqual(key, f"hedge_cut_{i % 3}")
            self.assertEqual((x, y, depth, scale, yaw), (2 * i - 31, 7.0, 0.0, (1.0,) * 3, (i - 17) * 0.097))

    def test_keep_cut_footprint(self):
        rows = json.loads(Path(__file__).with_name("wattle_release.json").read_bytes())
        self.assertEqual([row["name"] for row in rows], [f"SM_hedge_{i}" for i in range(7)])
        for i, row in enumerate(rows):
            with self.subTest(plant=i):
                v, t, c = section(i)
                self.assertEqual(len(t), row["triangles"])
                self.assertLess(len(t), 4000)
                self.assertEqual(c.shape, v.shape)
                self.assertTrue(np.isfinite(v).all() and np.isfinite(c).all())
                self.assertTrue(((c >= 0) & (c <= 1)).all())
                self.assertTrue(((t >= 0) & (t < len(v))).all())
                a, b, d = v[t].transpose(1, 0, 2)
                self.assertGreater(np.linalg.norm(np.cross(b - a, d - a), axis=1).min(), 1e-5)
                low, high = v.min(0), v.max(0)
                np.testing.assert_allclose([low, high], row["bounds"], atol=1.0e-5)
                self.assertTrue(-1.34 < low[0] < -1.0 and 1.0 < high[0] < 1.34)
                self.assertTrue(-1.0 < low[1] < 0.0 < high[1] < 1.0)
                self.assertTrue(-0.11 < low[2] < 0)
                self.assertAlmostEqual(high[2], hedge(i)[0][:, 2].max(), delta=1.0e-5)
                # The understorey grows from both sides below head height.
                stems = hedge(i)[0]
                lower = v[len(stems) :]
                for sign in (-1, 1):
                    self.assertTrue(((lower[:, 2] < 0) & (sign * lower[:, 1] > 0)).any())
                    self.assertTrue(
                        ((lower[:, 2] > 0.37) & (lower[:, 2] < 1.2) & (sign * lower[:, 1] > 0.4)).any()
                    )

    def test_breach_patch(self):
        rows = json.loads(Path(__file__).with_name("wattle_cut.json").read_bytes())
        self.assertEqual([r["name"] for r in rows], [f"SM_hedge_cut_{i}" for i in range(3)])
        for i, row in enumerate(rows):
            v, t, c = breach(i)
            self.assertEqual(len(t), row["triangles"])
            self.assertLess(len(t), 900)
            self.assertTrue(np.all(np.abs(v[:, :2]) < 1.0))
            self.assertTrue(-0.11 < v[:, 2].min() < 0.0 < v[:, 2].max() < 0.27)
            self.assertTrue(((c >= 0) & (c <= 1)).all())
            np.testing.assert_allclose([v.min(0), v.max(0)], row["bounds"], atol=1.0e-5)
            a, b, d = v[t].transpose(1, 0, 2)
            self.assertGreater(np.linalg.norm(np.cross(b - a, d - a), axis=1).min(), 1.0e-5)
            original = cut(i)
            if i == 2:
                for old, new in zip(original, (v, t, c), strict=True):
                    np.testing.assert_array_equal(old, new)
                continue
            # Keep the centre of every gap visually open even on a single cut.
            extra = v[len(original[0]) :]
            self.assertTrue(np.all(extra[:, 0] * (1 if i == 0 else -1) > 0.12))
            # The mounds at the sides must cross grade.
            spans = (np.min(v[t, 2], axis=1) < 0.0) & (np.max(v[t, 2], axis=1) > 0.0)
            self.assertGreater(np.sum(np.cross(b - a, d - a)[spans, 2].clip(min=0.0)) * 0.5, 0.30)

    def test_delivery_paths(self):
        files = json.loads(Path(__file__).with_name("wattle_install.json").read_bytes())
        expected = (
            [f"SM_hedge_{i}" for i in range(7)] + [f"SM_hedge_cut_{i}" for i in range(3)] + ["M_ValeThorn"]
        )
        self.assertEqual(
            set(files), {"Install/Content/Environment/Dressing/Meshes/" + key + ".uasset" for key in expected}
        )
        for pin in files.values():
            self.assertRegex(pin, r"^[0-9a-f]{64}$")

    def test_no_unknown_hedges(self):
        for i in (-1, 7):
            with self.assertRaises(ValueError):
                section(i)
        for i in (-1, 3):
            with self.assertRaises(ValueError):
                breach(i)
