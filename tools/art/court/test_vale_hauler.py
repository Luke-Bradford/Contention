"""Truck release, import axes and the removed cargo cover. No editor needed."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from vale_hauler_rules import PARTS, checked_kit, private_project, runtime_record, strip_canvas

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'unreal'))
from asset_import_rules import attach_sockets_cm, check_record
sys.path.pop(0)


class ValeTruck(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((HERE/'vale_hauler.json').read_bytes())

    def test_axes_and_sockets(self):
        for row in self.doc['states']:
            self.assertEqual(row['name'], PARTS[row['state']])
            check_record(row)
            job = check_record(runtime_record(row))
            lo, hi = job['bounds_min_m'], job['bounds_max_m']
            np.testing.assert_allclose(np.subtract(hi, lo), job['size'])
            sites = dict(attach_sockets_cm(job))
            self.assertEqual(len(sites), 5)
            for i, (x, y, z) in enumerate(row['attach_m']['hatches']):
                self.assertEqual(sites[f'Hatch_{i}'], (-100*y, -100*x, 100*z))
            self.assertEqual(sites['Fire'], sites['Hatch_0'])
            self.assertEqual(sites['Smoke'], sites['Hatch_1'])

    def test_wreck_exposes_supports(self):
        tarp = [[-1.25, -.55, 1.45], [1.25, -.55, 1.45], [0, 4.3, 2.6]]
        hoop = [[1.2, 1.86, 1.43], [1.2, 1.86, 2.1], [0, 1.86, 2.6]]
        v = np.array(tarp+hoop)
        f = np.array([[0, 1, 2], [3, 4, 5]])
        result, tri, colors = strip_canvas(v, f, v)
        np.testing.assert_array_equal(tri, [[0, 1, 2]])
        np.testing.assert_array_equal(colors, hoop)
        np.testing.assert_array_equal(result[0], hoop[0])
        self.assertLess(result[-1, 2], 2.1)
        for bad in (hoop+hoop, tarp+tarp):
            with self.assertRaises(ValueError):
                strip_canvas(np.array(bad), f, v)

    def test_preflight_all_three(self):
        with TemporaryDirectory() as temp:
            dest = Path(temp)
            for row in self.doc['states']:
                path = dest/(row['name']+'.fbx')
                data = row['state'].encode()
                path.write_bytes(data)
                row['sha256'] = sha256(data).hexdigest()
                path.with_suffix('.json').write_text(json.dumps(row))
            (dest/'truck.json').write_text(json.dumps(self.doc))
            self.assertEqual(len(checked_kit(dest, check_record)), 3)
            path.write_bytes(b'truncated')
            with self.assertRaises(ValueError):
                checked_kit(dest, check_record)

    def test_private_stage_only(self):
        with TemporaryDirectory() as temp:
            stage = Path(temp)/'Saved/Court/Stage'
            target = stage/'Content/Units/Vehicles'
            target.mkdir(parents=True)
            script = stage/'tools/art/court/import.py'
            script.parent.mkdir(parents=True)
            script.touch()
            self.assertEqual(private_project(stage, script), stage.resolve())
            with self.assertRaises(ValueError):
                private_project(temp, script)
            briar = stage/'Content/Environment/Dressing/Meshes'
            briar.mkdir(parents=True)
            self.assertEqual(private_project(stage, script, include_briar=True), stage.resolve())
            for stale in ('SM_hedge_6.uasset', 'M_ValeBriar.uasset'):
                existing = briar/stale
                existing.touch()
                with self.assertRaisesRegex(ValueError, 'fresh staging copy'):
                    private_project(stage, script, include_briar=True)
                self.assertEqual(list(target.iterdir()), [])
                existing.unlink()
            (target/(PARTS['wreck']+'.uasset')).touch()
            with self.assertRaises(ValueError):
                private_project(stage, script)
