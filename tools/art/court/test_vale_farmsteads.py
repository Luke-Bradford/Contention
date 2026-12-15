import json
from pathlib import Path
import unittest

import numpy as np

from vale_farmsteads import BARNS, COTTAGES, MAP, PROFILES, reshape, sha, shelter, survey


class Farmsteads(unittest.TestCase):
    def test_release(self):
        rows = survey()
        self.assertEqual((len(COTTAGES), len(BARNS)), (4, 9))
        release = json.loads(Path(__file__).with_name('vale_farmsteads_release.json').read_bytes())
        self.assertEqual(sha(MAP), release['map_sha256'])
        self.assertEqual(rows.keys(), release['plots'].keys())
        for key, plot in rows.items():
            row = release['plots'][key]
            self.assertEqual({k: row[k] for k in plot}, plot)
            self.assertEqual(row['mesh'], 'SM_'+plot['source']+'_'+key)
            self.assertEqual(row['weather'], 'T_Vale_'+key+'.png')
            self.assertEqual(set(row), set(plot) | {'weather', 'triangles', 'mesh',
                                                    'record', 'texture', 'sha256'})
            self.assertIs(type(row['triangles']), int)
            self.assertGreater(row['triangles'], 20000)
        for channel in ['sha256', 'record', 'texture']:
            values = {r[channel] for r in release['plots'].values()}
            self.assertEqual(len(values), len(rows))
            for value in values:
                self.assertRegex(value, '^[0-9a-f]{64}$')

    def test_silhouettes_and_doors(self):
        dressing = json.loads(MAP.with_name('dressing.json').read_bytes())
        doors = {r['id']: {e['side'] for e in r['entrances'] if 'door' in e['kind']}
                 for r in dressing['buildings']}
        heights = set()
        for key in PROFILES:
            pts = np.array([[0., 0., 7.], [0., 3., 1.9], [0., 0., 0.]])
            result = reshape(pts.copy(), key)
            np.testing.assert_array_equal(pts[1:], result[1:])
            heights.add(result[0, 2])
            for material, corners in shelter(key):
                self.assertIn(material, ('Ash', 'Sheet'))
                self.assertGreaterEqual(np.min(corners, axis=0)[2], 0)
                x = np.asarray(corners)[:, 0]
                side = 'W' if x.max() < 0 else 'E'
                self.assertNotIn(side, doors[key])
                self.assertIn('E' if side == 'W' else 'W', doors[key])
                self.assertGreaterEqual(abs(x).min(), (4.5 if key in COTTAGES else 6.)-.08)
        self.assertEqual(len(heights), len(PROFILES))
