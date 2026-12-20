"""Exercise both fallen halves from public footprints without private source meshes."""

import json
from math import isclose
from random import Random
import unittest
from pathlib import Path

import numpy as np

from course_export import Heap, damage
from course_mesh import GLASS, Mesh, SOURCE, clip, r20, repair_uv, retain, survey


class CourseTests(unittest.TestCase):
    def test_split_and_pivot(self):
        for key, centre, size in (
            ("farmhouse", (76 / 11, 89 / 11), (16, 14)),
            ("village_house_1", (32 / 3, 11 / 3), (20, 8)),
        ):
            for side in ("low", "high"):
                plan = survey(key, side)
                np.testing.assert_allclose([plan.cx, plan.cy], centre)
                self.assertTrue(isclose(plan.split, size[1] / 2))
                # North is negative Unreal Y. A low collapse leaves the north wall.
                self.assertEqual(plan.kept(size[1]) > 0, side == "low")
                lo, hi = plan.sockets()
                np.testing.assert_allclose(np.subtract(hi, lo), [100 * size[0], 100 * size[1], 0])
                self.assertNotAlmostEqual(lo[1], -hi[1])
                self.assertNotAlmostEqual(lo[0], -hi[0])
                for x, y in plan.corners:
                    e, up, s = plan.to_glb((x, y, 0.0))
                    self.assertAlmostEqual(e + plan.cx, x)
                    self.assertAlmostEqual(plan.cy - s, y)
                    self.assertEqual(up, 0.0)

    def test_reject_mismatched_inputs(self):
        with self.assertRaises(ValueError):
            survey("village_house_1", "other")
        with self.assertRaises(ValueError):
            retain(Mesh(survey("farmhouse", "low")), b"wrong source")

    def test_cut_preserves_colour_and_uv(self):
        poly = [
            np.array([x, y, z, u])
            for x, y, z, u in ((0.0, 0.0, -2.0, 0.3), (0.0, 0.0, 2.0, 0.9), (3.0, 0.0, -2.0, 0.4))
        ]
        clipped = clip(poly, 2, 0.0, -1)
        self.assertEqual(len(clipped), 4)
        np.testing.assert_allclose(clipped[1], [0.0, 0.0, 0.0, 0.6])
        np.testing.assert_allclose(clipped[2], [1.5, 0.0, 0.0, 0.65])
        self.assertTrue(all(v[2] <= 0.0 for v in clipped))

    def test_repair_collapsed_uv_only(self):
        tri = np.zeros((3, 13))
        tri[:, :3] = [[7.0, 0.0, 1.0], [7.0, 0.0, 2.0], [7.0, 1.0, 1.0]]
        tri[:, 6:8] = [[0.2, 0.1], [0.2, 0.7], [0.2, 0.6]]
        tri[:, 8:] = 0.82
        original = tri.copy()
        repair_uv(tri)
        np.testing.assert_allclose(tri[:, 6:8], tri[:, 1:3])
        np.testing.assert_array_equal(tri[:, 8:], original[:, 8:])
        tri[:, 6] *= 0.7
        before = tri.copy()
        repair_uv(tri)
        np.testing.assert_array_equal(tri, before)

    def test_rubble_bearing(self):
        for side in ("low", "high"):
            m = Mesh(survey("farmhouse", side))
            bed = Heap(m, Random(4), 0.0, 8.0, 7.0)
            for i, j in ((0, 0), (1, 5), (7, 8)):
                a = np.asarray(bed.corner(i, j))
                b = np.asarray(bed.corner(i + 1, j + 1))
                for t in (0.2, 0.6):
                    q = (1.0 - t) * a + t * b
                    y = -m.plan.kept(q[1])
                    h = bed.at(q[0], y)
                    points = np.array([a if t < 0.5 else b, bed.corner(i + 1, j), bed.corner(i, j + 1)])
                    n = np.cross(points[1] - points[0], points[2] - points[0])
                    self.assertAlmostEqual(n @ (h - points[0]), 0.0)
            with self.assertRaises(ValueError):
                bed.at(-0.1, 0.0)

    def test_generated_structure(self):
        for key in SOURCE:
            for side in ("low", "high"):
                plan = survey(key, side)
                m = Mesh(plan)
                damage(m)
                data = m.encode()
                doc, binary = r20._glb_parts(data)
                self.assertEqual(doc["nodes"], [{"mesh": 0, "name": plan.asset}])
                self.assertEqual(doc["buffers"][0]["byteLength"], len(binary))
                self.assertNotIn(GLASS, m.rows)
                self.assertTrue(set(m.rows) <= set(r20.SETS))
                self.assertLess(sum(map(len, m.rows.values())), 60000)
                for verts in m.rows.values():
                    rows = np.asarray(verts)
                    np.testing.assert_allclose(np.linalg.norm(rows[:, 3:6], axis=1), 1.0)
                    self.assertTrue(np.isfinite(rows).all())
                xyz = np.asarray([v[:3] for vs in m.rows.values() for v in vs])
                d = plan.kept(plan.cy - xyz[:, 2])
                self.assertLess(xyz[d < -0.85, 1].max(), 2.1)
                self.assertGreater(-d.min(), plan.split + 1.0)
                self.assertLess(-d.min(), plan.split + 3.0)
                self.assertLess(d.max(), plan.split + 0.45)
                self.assertGreater(xyz[d > 0.85, 1].max(), 2.68)
                self.assertLess(xyz[:, 1].max(), 3.25)

    def test_install_record(self):
        files = json.loads(Path(__file__).with_name("course_install.json").read_bytes())
        self.assertEqual(
            set(files),
            {
                "Install/Content/Environment/Buildings/Meshes/" + survey(key, side).asset + ".uasset"
                for key in SOURCE
                for side in ("low", "high")
            },
        )
        for value in files.values():
            self.assertRegex(value, r"^[0-9a-f]{64}$")

    def test_release_record(self):
        files = json.loads(Path(__file__).with_name("course_release.json").read_bytes())
        self.assertEqual(
            set(files),
            {"parts.json"} | {survey(key, side).asset + ".glb" for key in SOURCE for side in ("low", "high")},
        )
        for value in files.values():
            self.assertRegex(value, r"^[0-9a-f]{64}$")
