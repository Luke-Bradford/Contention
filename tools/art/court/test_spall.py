"""Public plan, removal and rebuild checks for the roof presentation."""

from hashlib import sha256
import json
import sys
from unittest.mock import patch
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

    def test_shader_limits(self):
        with patch.dict(GABLES, edge=((0, 0, 20, 14, 6),), wide=((0, 0, 22, 2, 6),), tall=((0, 0, 2, 16, 6),)):
            marks = [(x, y, 2.0) for x, y in cells("edge")]
            self.assertEqual(pack("edge", marks, 7), [0xAAAAA] * 7 + [7])
            for name in ("wide", "tall"):
                with self.assertRaisesRegex(ValueError, "10 by 7"):
                    cells(name)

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
            for invalid in (marks * 2, [(0, 0, 3)], [(10, 0, 1)], [(-1, 0, 1)], [(0, -1, 1)], [(0, 0, 1.1)]):
                with self.assertRaises(ValueError):
                    pack(name, invalid, 2059)

    def test_behind_both_slopes(self):
        # Keep geometry coverage in CI even across floating point
        # library changes. Round sub-nanometre noise before the 0.1 mm grid.
        pins = {
            "village_house_1": "589c49825f0ab4dae89ab3faa190b7ecea110b2ace362ce8f9e5824d7aecf258",
            "farmhouse": "c482464239a1dfdbd42a5a59836dd3aebf8ee7e7b7625c238e8621924331fcb7",
        }
        for name, parts in GABLES.items():
            m = build(name)
            # Check both sides of every channel, including exact ties.
            # A change inside this interval must land on the same grid.
            for epsilon in (0., -1.e-10, 1.e-10):
                digest = sha256()
                for batch in m.rows.values():
                    values = np.asarray(batch) + epsilon
                    grid = np.rint(np.round(values, 9) * 10000)
                    digest.update(grid.astype("<i4").tobytes())
                self.assertEqual(digest.hexdigest(), pins[name], (name, epsilon))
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
                data = (dest / (got["asset"] + ".glb")).read_bytes()
                self.assertEqual(sha256(data).hexdigest(), got["sha256"])
                if sys.platform == "win32" and sys.version_info[:2] == (3, 14) and np.__version__ == "2.5.5":
                    self.assertEqual(got["sha256"], want["sha256"])
                else:
                    got.pop("sha256")
                    want.pop("sha256")
                self.assertEqual(got, want)
