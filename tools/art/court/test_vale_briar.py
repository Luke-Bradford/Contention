"""Hedge variation, extent and geometry at scatter scale."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from vale_briar import hedge
from vale_hauler_rules import checked_briar


class ValeHedge(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path(__file__).with_name('vale_briar.json').read_bytes())

    def test_seven_variants_on_cell_centre(self):
        self.assertEqual(len({row['sha256'] for row in self.rows}), 7)
        for index, row in enumerate(self.rows):
            xyz, faces, tint = hedge(index)
            self.assertEqual(row['name'], 'SM_hedge_'+str(index))
            self.assertEqual(len(faces), row['triangles'])
            self.assertLess(len(faces), 4400)
            np.testing.assert_allclose([xyz.min(0), xyz.max(0)], row['bounds'], atol=1e-5)
            self.assertTrue((np.abs(xyz[:, 0]) < 1.5).all())
            self.assertTrue((np.abs(xyz[:, 1]) < 1.1).all())
            self.assertTrue(-.1 < xyz[:, 2].min() < 0 < 1.8 < xyz[:, 2].max() < 2.4)
            self.assertEqual(tint.shape, xyz.shape)
            self.assertTrue(((tint > 0) & (tint < 1)).all())
            a, b, c = xyz[faces].transpose(1, 0, 2)
            self.assertTrue((np.linalg.norm(np.cross(b-a, c-a), axis=1) > 1e-8).all())

    def test_refuse_incomplete_set(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            (dest/'hedges.json').write_text(json.dumps(self.rows[:-1]))
            with self.assertRaisesRegex(ValueError, 'Wrong hedge release'):
                checked_briar(dest, dict)
            (dest/'hedges.json').write_text(json.dumps(self.rows))
            (dest/'SM_hedge_0.json').write_text(json.dumps(self.rows[0]))
            (dest/'SM_hedge_0.fbx').write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'Mismatched hedge files'):
                checked_briar(dest, dict)
