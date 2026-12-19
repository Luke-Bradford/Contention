"""Geometry, fall space, release and planting checks without Blender or Unreal."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import bough
import bough_checks
import bough_field
from bough_export import down
from brew_track import axis

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'unreal'))
from asset_import_rules import check_record
sys.path.pop(0)


class Bough(unittest.TestCase):
    def test_release(self):
        rows = json.loads((HERE / "bough_release.json").read_bytes())
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({row["sha256"] for row in rows}), 24)
        checked = set()

        def check(name, mesh):
            points, tri, paint = mesh
            row = by_name[name]
            check_record(row)
            checked.add(name)
            self.assertEqual(row["slots"], ["Bough"])
            self.assertEqual(row["triangles"], len(tri))
            self.assertTrue(np.isfinite(points).all())
            self.assertEqual(points.shape, paint.shape)
            self.assertTrue(((paint >= 0.) & (paint <= 1.)).all())
            self.assertTrue(((tri >= 0) & (tri < len(points))).all())
            a, b, c = points[tri].transpose(1, 0, 2)
            self.assertGreater(np.linalg.norm(np.cross(b - a, c - a), axis=1).min(), 1e-8)
            np.testing.assert_allclose([points.min(0), points.max(0)], row["bounds"], atol=1e-5)

        for name, kind, index in bough.keys():
            with self.subTest(name=name):
                model = bough.Plant(kind, index).build()
                check(name, model)
                v, f, c = model
                self.assertLess(v[:, 2].min(), 0.)
                self.assertAlmostEqual(v[:, 2].max(), bough.HEIGHTS[kind][index])
                if kind in ("grass", "shrub"):
                    self.assertLessEqual(len(f), 90 if kind == "grass" else 1100)
                    continue
                self.assertLessEqual(len(f), 32000)
                fallen = down(model)
                check(name + "_down", fallen)
                # Game-axis turn about +Y, before the horizontal yaw. Cover
                # both a full fall and a snapped length limited by the cells.
                height = v[:, 2].max()
                x, _, z = fallen[0].T
                self.assertLess((height * 0.05 - 0.05 - v[:, 0]).min(), -1)
                self.assertAlmostEqual((height * 0.05 - 0.05 - x).min(), 0., places=5)
                for length in (height, height * 0.5, 2., 1.):
                    self.assertAlmostEqual((z * length / height).max(), length)
                np.testing.assert_array_equal(v[:, 2], z)
                np.testing.assert_array_equal(fallen[1], f)
                np.testing.assert_array_equal(fallen[2], c)
        self.assertEqual(set(by_name), checked)

    def test_track_contact(self):
        # Sample the rendered triangles, including the ditch between the tree
        # and wheel marks. After the FBX Y flip then Ry(90) and Rz(90), the
        # local axes end up as (-up, right, forward).
        import brew_track as track

        vertices = track.surface()[0]
        surface = bough_field.Surface(vertices)
        xyz = np.asarray(vertices) * 0.01
        xs = np.unique(xyz[:, 0])
        grid = xyz.reshape(-1, len(xs), 3)
        cross = grid[:, 0, 1] - track.axis(xs[0])
        _, x, y, scale, _ = next(row for row in bough_field.margin_trees() if row[1] == -19)
        oak = bough.Plant("oak", 0).build()

        def clearance(v):
            height = v[:, 2].max()
            a, b, c = v.T
            along = x + scale * b
            over = y + c * 12 / height
            up = surface.height(x, y) - 0.05 + scale * (0.05 * height - a)
            return up - triangulated(along, over)

        def triangulated(along, over):
            across = over - np.interp(along, xs, grid[0, :, 1]) + cross[0]
            i = np.searchsorted(xs, along) - 1
            j = np.searchsorted(cross, across) - 1
            self.assertTrue(((i >= 0) & (i < len(xs) - 1) & (j >= 0) & (j < len(cross) - 1)).all())
            u = (along - xs[i]) / (xs[i + 1] - xs[i])
            w = (across - cross[j]) / (cross[j + 1] - cross[j])
            # Each quad has its diagonal between the two mixed corners.
            z = grid[:, :, 2]
            ground = (z[j, i] * np.maximum(0, 1 - u - w)
                      + z[j + 1, i + 1] * np.maximum(0, u + w - 1)
                      + z[j, i + 1] * np.minimum(u, 1 - w)
                      + z[j + 1, i] * np.minimum(1 - u, w))
            return ground

        # Use all origins. The analytic height diverges by centimetres
        # on the wider triangles at the ends of the track and across banks.
        roots = [row[1:3] for group in (bough_field.margin_trees, bough_field.scrub, bough_field.verge)
                 for row in group()]
        points = np.asarray(roots)
        heights = [surface.height(a, b) for a, b in roots]
        np.testing.assert_allclose(heights, triangulated(*points.T), atol=1.e-8)
        analytic = [track.bed(*p) for p in roots]
        self.assertGreater(np.max(np.subtract(analytic, heights)), 0.04)
        with self.assertRaises(ValueError):
            surface.height(200., 0.)
        with self.assertRaises(ValueError):
            surface.height(0., 300.)

        self.assertLess(clearance(oak[0]).min(), -4.0)
        settled = clearance(down(oak)[0])
        self.assertGreater(settled.min(), -0.05)
        self.assertLess(np.percentile(settled, 1), 0.05)

    def test_stubble_and_spoil(self):
        import bough_deposit
        from brew_track import bed

        detail = bough_deposit.deposit()
        self.assertEqual(len(detail.tri), 3 * 12048)
        points = np.asarray(detail.p)
        self.assertTrue(np.isfinite(points).all())
        self.assertEqual(len(points), len(detail.rgb))
        np.testing.assert_array_equal(np.sort(detail.tri), np.arange(len(points)))
        above = [z - bed(x, y) for x, y, z in detail.p]
        self.assertLess(min(above), 0)
        self.assertLess(max(above), 0.14)
        self.assertGreater(max(above), 0.10)

    def test_hollows(self):
        field = bough_field
        self.assertEqual(field.damp(0., field.margin(0.), -2.), 0.)
        self.assertEqual(field.damp(0., field.margin(0.) + 6., 0.5), 0.)
        self.assertEqual(field.damp(0., field.margin(0.) + 6., -1.), 1.)
        changed = [q for p, q in zip(field._verge(), field.verge(), strict=True) if p != q]
        self.assertEqual(len(changed), 3187)
        self.assertTrue(all(name.startswith("grass") for name, *_ in changed))
        wet = [field.damp(x, y, field.bed(x, y)) for _, x, y, _, _ in changed]
        self.assertGreater(np.mean(wet), 0.5)

    def test_litter(self):
        mask = bough_field.Footprints()
        self.assertEqual(mask.cover(0, 0), (0., 0.))
        self.assertEqual(mask.cover(0, 58), (0., 0.))
        for vegetation, channel in ((bough_field.margin_trees, 1), (bough_field.scrub, 0)):
            for _, x, y, *_ in vegetation():
                self.assertEqual(mask.cover(x, y)[channel], 1.)
                self.assertTrue(all(0 <= k <= 1 for k in mask.cover(x + 0.5, y - 0.25)))

    def test_field(self):
        trees = list(bough_field.margin_trees())
        self.assertEqual(trees, list(bough_field.margin_trees()))
        self.assertEqual([name for name, x, *_ in trees if x == -19], ["tree_oak_0"])
        kinds = {key.removeprefix("SM_") for key, *_ in bough.keys()}
        scrub, grass = list(bough_field.scrub()), list(bough_field.verge())
        self.assertGreater(sum(y - bough_field.margin(x) > 4. for _, x, y, _, _ in grass), 2400)
        self.assertEqual((len(trees), len(scrub), len(grass)), (154, 1441, 16584))
        cost = {row["name"].removeprefix("SM_"): row["triangles"]
                for row in json.loads((HERE / "bough_release.json").read_bytes())}
        self.assertEqual(sum(cost.get(name, 0) for name, *_ in trees + scrub + grass), 6885163)
        for key, x, y, scale, _ in trees + scrub:
            self.assertIn(key, kinds)
            self.assertGreater(abs(y - axis(x)), 5.0)
            self.assertGreater(scale, 0.)
        for key, x, y, scale, _ in grass:
            self.assertIn(key, kinds | {"weeds_0", "weeds_1"})
            self.assertGreater(scale, 0.)
            d = abs(y - axis(x))
            self.assertTrue((d <= 0.67 and abs(x) >= 5.5) or d >= 2.03)

    def test_reject_wrong_release_before_import(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            row = {"name": "SM_tree_oak_0", "sha256": sha256(b"bark").hexdigest()}
            header = json.dumps([row])
            pin = folder / "bough_release.json"
            pin.write_text(header, encoding="utf-8")
            sidecar = folder / "SM_tree_oak_0.json"
            sidecar.write_text(json.dumps(row), encoding="utf-8")
            fbx = sidecar.with_suffix(".fbx")
            fbx.write_bytes(b"bark")
            table = folder / "bough.json"
            with patch.object(bough_checks, "__file__", str(folder / "checks.py")):
                table.write_text("[]", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Wrong Bough"):
                    bough_checks.checked(folder, dict)
                table.write_text(header, encoding="utf-8")
                self.assertEqual(bough_checks.checked(folder, dict), [(fbx, row)])
                fbx.write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "Mismatched"):
                    bough_checks.checked(folder, dict)
                fbx.write_bytes(b"bark")
                sidecar.write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Mismatched"):
                    bough_checks.checked(folder, dict)
