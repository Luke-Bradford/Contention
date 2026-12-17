"""Geometry, finish, pairing and handoff checks for #1040."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from wreck_finish import finish, kit, refine
from wreck_records import PAIRS, UNITS, pair, records, socket_cm


class WreckKit(unittest.TestCase):
    def test_off_centre_ring_and_forward_axis_in_battle(self):
        for p in [(1, 0, 0), (.87, -.29, 2.45), (.06, -.2, 2.07)]:
            x, y, z = socket_cm(dict(turret_ring_m=kit(p).tolist()))
            np.testing.assert_allclose([y, -x, z], np.array(p)*[100, -100, 100])

    def test_seated_and_thrown_pivots(self):
        b = dict(state='turret_off', turret_ring_m=[0, -.35, 1.87], separation_m=[.1, -2.35, 2.25])
        t = dict(turret_ring_m=[-.1, 2, -.38], mount_m=b['separation_m'])
        pair(b, t)
        pair(dict(b, separation_m=[.10001, -2.35, 2.25]), t)
        for change in [dict(state='burnt'), dict(separation_m=[0, 0, 0]),
                       dict(turret_ring_m=[0, -.35, 1.86]), dict(turret_ring_m=[False, 0, 0]),
                       dict(turret_ring_m=[0, 0, float('nan')])]:
            with self.assertRaises(ValueError):
                pair({**b, **change}, t)

    def test_subdivision_preserves_plate_plane_uv_winding_and_area(self):
        p = np.array([[[0., 0., 2., 0.], [5., 0., 2., 1.], [0., 2., 2., 0.]]])
        a, b, c = refine(p).transpose(1, 0, 2)
        cross = np.cross((b-a)[:, :3], (c-a)[:, :3])
        self.assertGreater(cross[:, 2].min(), 0)
        self.assertAlmostEqual(cross[:, 2].sum(), 10.)
        for v in (a, b, c):
            np.testing.assert_allclose(v[:, 3], v[:, 0]/5)
            np.testing.assert_allclose(v[:, 2], 2)

    def test_dark_source_retained_paint_and_ash_above(self):
        x, y = np.meshgrid(np.linspace(-3, 3, 70), np.linspace(-1, 1, 40))
        xyz = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, 2.)))
        base = np.full_like(xyz, [.06, .11, .028])
        def plate(stripped, up):
            return finish(xyz, base, np.full(len(xyz), up), [(0, 0)], 2., stripped, .2, False)
        cool, hot = plate(False, 1), plate(True, 1)
        self.assertLess(cool[(abs(x)+abs(y)).ravel() < .12].mean(), .02)
        self.assertGreater(cool[:, 1].mean()-cool[:, 0].mean(), .015)
        self.assertGreater(hot[:, 0].mean(), hot[:, 1].mean())
        self.assertGreater(hot[:, 2].mean(), plate(True, 0)[:, 2].mean()+.025)

    def test_reject_mutated_record_or_mesh_before_editor_writes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root/'Vehicles'
            d.mkdir()
            index = {}
            for u in UNITS:
                for state, parts in PAIRS.items():
                    for suffix in parts:
                        name = f'SM_{u}_{suffix}'
                        row = dict(name=name, unit=u, state=suffix, mount_m=[0]*3, separation_m=[0]*3,
                                   turret_ring_m=[0]*3, sha256=sha256(b'abc').hexdigest(), slots=['BurntSteel'])
                        data = json.dumps(row).encode()
                        (d/f'{name}.json').write_bytes(data)
                        (d/f'{name}.fbx').write_bytes(b'abc')
                        index[name] = dict(source=f'assets/{u}/{state}_lod0.glb',
                                           record_sha256=sha256(data).hexdigest())
            (root/'wrecks.json').write_bytes(json.dumps(index).encode())
            def load(path):
                return json.loads(Path(path).read_bytes())
            self.assertEqual(len(records(root, load)), 48)
            for part in index:
                for path in (d/f'{part}.fbx', d/f'{part}.json'):
                    with self.subTest(file=path.name):
                        before = path.read_bytes()
                        path.write_bytes(before+b' ')
                        with self.assertRaises(ValueError):
                            records(root, load)
                        path.write_bytes(before)
            missing = index.copy()
            missing.pop('SM_adc_ifv_seated')
            for bad in (missing, dict(index, extra={}), []):
                (root/'wrecks.json').write_bytes(json.dumps(bad).encode())
                with self.assertRaisesRegex(ValueError, 'Missing or unexpected'):
                    records(root, load)
