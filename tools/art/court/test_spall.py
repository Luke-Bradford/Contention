"""Public plan, removal and rebuild checks for the roof presentation."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from course_mesh import BOARD, BRICK, TILE, survey
from spall import GABLES, RISE, cells, origin, pack, plane
from spall_export import build, export


class SpallTests(unittest.TestCase):
    def test_southwest_grid(self):
        for name, count in (("village_house_1", 36), ("farmhouse", 44)):
            p = survey(name, "low")
            np.testing.assert_allclose(origin(name), [p.cx, p.cy])
            expected = {(x // 2, y // 2) for a, b, c, d in p.strips()
                        for x in range(int(a), int(b), 2) for y in range(int(c), int(d), 2)}
            self.assertEqual(len(expected), count)
            self.assertEqual(cells(name), expected)
            for x, y in expected:
                z, slope = plane(name, x, y)
                self.assertTrue(3 < z <= 9 and -1 <= slope <= 1)

    def test_packed_read_and_clear(self):
        for name in GABLES:
            marks = [(x, y, 1 + (x + y) % 2) for x, y in sorted(cells(name))]
            rows = pack(name, marks, 2059)
            self.assertEqual(len(rows), 8)
            self.assertEqual(rows[7], 11)
            self.assertEqual(rows, pack(name, reversed(marks), 2059))
            self.assertEqual(rows, [int(v) for v in np.asarray(rows, dtype=np.float32)])
            for x, y, side in marks:
                self.assertEqual(side, (rows[y] >> (2 * x)) & 3)
            self.assertEqual([0] * 8, pack(name, marks, 2059, gone=True))
            self.assertEqual([0] * 8, pack(name, [(0, 0, 0)], 2059))
            self.assertEqual([0] * 8, pack(name, [], 2059))
            for invalid in (marks * 2, [(0, 0, 3)], [(10, 0, 1)], [(-1, 0, 1)]):
                with self.assertRaises(ValueError):
                    pack(name, invalid, 2059)

    def test_behind_both_slopes(self):
        for name, parts in GABLES.items():
            m = build(name)
            self.assertEqual(list(m.rows), [BOARD, BRICK, TILE])
            shards = np.asarray(m.rows[TILE])
            self.assertLess(len(shards) // 3, 1800)
            self.assertTrue(np.isfinite(shards).all())
            for face in shards.reshape(-1, 3, 13):
                self.assertTrue(np.all(face[0, 8:10] == face[:, 8:10]))
                i = int(face[0, 8]) - 2
                self.assertIn((i % 10, i // 10), cells(name))
                self.assertIn(face[0, 9], (1, 2))
            table = np.asarray(m.rows[BOARD])
            self.assertTrue(np.isfinite(table).all())
            self.assertLess(sum(len(v) // 3 for v in m.rows.values()), 8000)
            e = table[:, 0] + m.plan.cx
            n = m.plan.cy - table[:, 2]
            z = table[:, 1]
            inside = np.zeros(len(z), dtype=bool)
            for x, y, w, h, base in parts:
                run = h / 2 - abs(n - y - h / 2)
                under = base + run * RISE * 2 / h
                inside |= (e >= x) & (e <= x + w) & (run >= 0) & (z < under + 0.032)
            self.assertTrue(inside.all(), (name, (~inside).sum()))

    def test_export(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "attics"
            export(dest)
            expected = json.loads(Path(__file__).with_name("spall_attics.json").read_bytes())
            rows = json.loads((dest / "attics.json").read_bytes())
            for got, want in zip(rows, expected, strict=True):
                # Exact bytes are checked on the import host. A different
                # NumPy or C math library can round float trig differently.
                got.pop("sha256")
                want.pop("sha256")
                self.assertEqual(got, want)
