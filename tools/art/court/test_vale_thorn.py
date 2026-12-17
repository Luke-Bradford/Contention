"""Geometry, draw budget and release separation for the Vale crossing."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from vale_hauler_rules import BRIAR_NAMES, CUT_NAMES, checked_briar, checked_thorn, check_targets
from vale_thorn import cut, hedge

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'unreal'))
from asset_import_rules import check_record
sys.path.pop(0)


class ValeThorn(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((HERE/'vale_thorn.json').read_bytes())
        self.cut = json.loads((HERE/'vale_thorn_cut.json').read_bytes())

    def test_sections(self):
        self.assertEqual([row['name'] for row in self.rows], BRIAR_NAMES)
        self.assertEqual(len(set(row['sha256'] for row in self.rows)), 7)
        old = json.loads((HERE/'vale_briar.json').read_bytes())
        for i, row in enumerate(self.rows):
            check_record(row)
            xyz, tri, paint = hedge(i)
            self.assertEqual(row['slots'], ['Thorn'])
            self.assertEqual(row['triangles'], len(tri))
            self.assertLess(len(tri)*2, old[i]['triangles'])
            self.assertLess(len(tri), 1500)
            self.assertEqual(xyz.shape, paint.shape)
            self.assertTrue(np.all((paint >= 0) & (paint <= 1)))
            self.assertTrue(np.all((tri >= 0) & (tri < len(xyz))))
            lo, hi = xyz.min(axis=0), xyz.max(axis=0)
            np.testing.assert_allclose([lo, hi], row['bounds'], atol=1e-5)
            # Keep the crown within the same neighbourhood when a section
            # disappears. Always root below ground on the flat.
            self.assertTrue(-1.45 < lo[0] < -1 and 1 < hi[0] < 1.45)
            self.assertTrue(-1 < lo[1] < 0 < hi[1] < 1)
            self.assertTrue(-.10 < lo[2] < 0 and 1.7 < hi[2] < 2.5)
            a, b, c = xyz[tri].transpose(1, 0, 2)
            area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
            self.assertTrue((area > 1e-5).all())

    def test_footprint_of_cut_patches(self):
        self.assertEqual([row['name'] for row in self.cut], CUT_NAMES)
        for i, row in enumerate(self.cut):
            check_record(row)
            xyz, tri, paint = cut(i)
            self.assertEqual(row['slots'], ['Thorn'])
            self.assertEqual(len(tri), row['triangles'])
            self.assertEqual(len(tri), 346)
            self.assertEqual(xyz.shape, paint.shape)
            self.assertTrue(np.all((paint >= 0) & (paint <= 1)))
            self.assertTrue(np.all(np.abs(xyz[:, :2]) < 1))
            self.assertTrue(-.11 < xyz[:, 2].min() < 0 < xyz[:, 2].max() < .27)
            np.testing.assert_allclose([xyz.min(axis=0), xyz.max(axis=0)], row['bounds'], atol=1e-5)
            a, b, c = xyz[tri].transpose(1, 0, 2)
            self.assertTrue((np.linalg.norm(np.cross(b-a, c-a), axis=1) > 1e-5).all())

    def test_release_is_distinct_and_checks_the_last_cut(self):
        with TemporaryDirectory() as temp:
            dest = Path(temp).resolve()
            (dest/'Cut').mkdir()
            for folder, rows, file in ((dest, self.rows, 'vale_thorn.json'),
                                       (dest/'Cut', self.cut, 'vale_thorn_cut.json')):
                for row in rows:
                    path = folder/(row['name']+'.fbx')
                    path.write_bytes(row['name'].encode())
                    row['sha256'] = sha256(path.read_bytes()).hexdigest()
                    path.with_suffix('.json').write_text(json.dumps(row))
                (folder/'hedges.json').write_text(json.dumps(rows))
                (dest/file).write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, 'Wrong hedge release'):
                checked_briar(dest, check_record)
            with patch('vale_hauler_rules.__file__', str(dest/'rules.py')):
                self.assertEqual(len(checked_thorn(dest, check_record)), 10)
                path.write_bytes(b'broken')
                with self.assertRaisesRegex(ValueError, 'SM_hedge_cut_2'):
                    checked_thorn(dest, check_record)
            (dest/'M_ValeThorn.uasset').touch()
            with self.assertRaisesRegex(ValueError, 'fresh staging'):
                check_targets(dest, [*BRIAR_NAMES, *CUT_NAMES, 'M_ValeThorn'])
