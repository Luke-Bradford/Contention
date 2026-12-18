"""Wreck13 repaint and carrier checks without an editor."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from door_geometry import DOORS as EXPORTED
from wreck_records import DOORS, PAIRS, SHAPES, split_records


class WreckPanels(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'Vehicles').mkdir()
        self.index = {}
        self.bodies = {}
        for unit in ('adc_ltv', 'edp_ltv'):
            for state, _ in PAIRS.values():
                base = f'SM_{unit}_{state}'
                body = dict(unit=unit, state=state, slots=['BurntSteel'])
                self.bodies[base] = dict(body, turret_ring_m=[0, 0, 2], attach_m={'fire': [1, 2, 3]})
                self.write(base+'_carrier', self.bodies[base])
                for i, key in enumerate(EXPORTED):
                    for shape in SHAPES:
                        self.write(f'{base}_{key}_{shape}', dict(body, mount_m=[i, -.7, 1.25]))

    def write(self, name, fields):
        p = self.root/'Vehicles'/name
        data = name.encode()
        p.with_suffix('.fbx').write_bytes(data)
        meta = json.dumps(dict(fields, name=name, sha256=sha256(data).hexdigest())).encode()
        p.with_suffix('.json').write_bytes(meta)
        self.index[name] = sha256(meta).hexdigest()

    def read(self):
        (self.root/'wreck_doors.json').write_text(json.dumps(self.index), encoding='utf8')
        return split_records(self.root, self.bodies, lambda p: json.loads(Path(p).read_bytes()))

    def test_all_states_and_axis_conversion(self):
        self.assertEqual(DOORS, EXPORTED)
        rows = self.read()
        self.assertEqual(len(rows), 78)
        for base in self.bodies:
            pins = rows[base+'_carrier']['panel_sockets_cm']
            self.assertEqual(pins, {'Door_'+k: (i*100, 70, 125) for i, k in enumerate(EXPORTED)})

    def test_incomplete_and_changed_piece(self):
        name = 'SM_adc_ltv_disabled_neg_front_broken'
        entry = self.index.pop(name)
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.read()
        self.index[name] = entry
        (self.root/'Vehicles'/(name+'.fbx')).write_bytes(b'other mesh')
        with self.assertRaisesRegex(ValueError, 'Wrong wreck'):
            self.read()

    def test_changed_sidecar_and_coincident_pins(self):
        base = 'SM_adc_ltv_burnt'
        path = self.root/'Vehicles'/(base+'_neg_front_whole.json')
        row = json.loads(path.read_bytes())
        path.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Changed panel record'):
            self.read()
        for x in (1., .995):
            for shape in SHAPES:
                self.write(base+'_neg_front_'+shape, row | dict(mount_m=[x, -.7, 1.25]))
            with self.assertRaisesRegex(ValueError, 'Overlapping'):
                self.read()

    def test_wrong_hinge_or_vehicle(self):
        name = 'SM_edp_ltv_turret_off_pos_rear_bent'
        row = json.loads((self.root/'Vehicles'/(name+'.json')).read_bytes())
        for change in (dict(mount_m=[3, 1, 2]), dict(mount_m=[3, -.7, float('nan')]),
                       dict(state='burnt'), dict(unit='adc_ltv')):
            self.write(name, row | change)
            with self.assertRaises(ValueError):
                self.read()

    def test_carrier_must_keep_fire_and_ring(self):
        base = 'SM_adc_ltv_burnt'
        for change in (dict(turret_ring_m=[0, 1, 2]), dict(attach_m={})):
            self.write(base+'_carrier', self.bodies[base] | change)
            with self.assertRaisesRegex(ValueError, 'Carrier sockets'):
                self.read()


class Upgrade(unittest.TestCase):
    def setUp(self):
        combat, char = Mock(), Mock()
        combat.FOLDER = '/Game/Bench/Court/Combat'
        char.FOLDER13 = combat.FOLDER+'/Wreck13'
        char.NAME = 'M_Wreck13Char'
        char.PATH = char.FOLDER13+'/'+char.NAME
        with patch.dict(sys.modules, unreal=Mock(), combat_import=combat, wreck_char=char), \
                patch.object(sys, 'path', sys.path.copy()):
            importer = runpy.run_path(str(Path(__file__).with_name('wreck_import.py')))
        self.flag = importer['flag']
        self.apply_finish = importer['apply_finish']
        self.run_import = importer['run']
        self.char, self.lib = char, combat.LIB
        self.rows = {'first': {}, 'last': {}}

    def test_only_light_bodies_get_a_residency_floor(self):
        material = Mock()
        names = {f'SM_{side}_ltv_{body}{suffix}' for side in ('adc', 'edp')
                 for body in ('burnt', 'disabled', 'turret_off') for suffix in ('', '_carrier')}
        self.assertEqual(self.apply_finish.__globals__['LIGHT_BODIES'], names)
        for name in (*sorted(names), 'SM_adc_ltv_burnt_pos_front_whole', 'SM_edp_mbt_burnt', 'SM_adc_ltv_seated'):
            for kb in (0, 255, 256, 1024):
                with self.subTest(name=name, kb=kb):
                    mesh = Mock()
                    mesh.get_name.return_value = name
                    mesh.get_material.return_value = material
                    old = mesh.get_editor_property.return_value
                    old.get_editor_property.return_value = kb
                    change = name in names and kb < 256
                    self.assertEqual(self.apply_finish(mesh, material), change)
                    if change:
                        new = old.copy.return_value
                        new.set_editor_property.assert_called_once_with('target_minimum_residency_in_kb', 256)
                        mesh.set_editor_property.assert_called_once_with('nanite_settings', new)
                    else:
                        mesh.set_editor_property.assert_not_called()
                    old.set_editor_property.assert_not_called()
                    mesh.set_material.assert_not_called()

    def test_bad_last_mesh_prevents_any_write(self):
        first = Mock()
        self.lib.load_asset.side_effect = [first, None]
        run = self.run_import
        check = Mock(side_effect=[None, ValueError('bad last')])
        with patch.dict(run.__globals__, records=Mock(return_value=self.rows), check=check):
            with self.assertRaisesRegex(ValueError, 'bad last'):
                run(Path('unused'), upgrade=True)
            for options in (dict(verify=True), dict(doors=Path('unused'))):
                with self.assertRaisesRegex(ValueError, 'upgrade alone'):
                    run(Path('unused'), upgrade=True, **options)
        self.char.material.assert_not_called()
        first.set_material.assert_not_called()
        self.lib.save_loaded_asset.assert_not_called()

    def test_resume_uses_existing_coat_without_resaving_first(self):
        done, waiting = Mock(), Mock()
        self.lib.load_asset.side_effect = [done, waiting]
        coat = self.char.material.return_value
        done.get_material.return_value = coat
        run = self.run_import
        with patch.dict(run.__globals__, records=Mock(return_value=self.rows), check=Mock()):
            run(Path('unused'), upgrade=True)
        done.set_material.assert_not_called()
        waiting.set_material.assert_called_once_with(0, coat)
        self.lib.save_loaded_asset.assert_called_once_with(waiting, False)

    def test_refreshes_only_meshes_needing_new_residency(self):
        first, last, install = Mock(), Mock(), Mock()
        first.get_name.return_value = 'SM_adc_ltv_disabled'
        first.get_editor_property.return_value.get_editor_property.return_value = 0
        last.get_name.return_value = 'SM_edp_mbt_burnt'
        self.lib.load_asset.side_effect = [first, last]
        run = self.run_import
        root = Path('private')
        with patch.dict(run.__globals__, records=Mock(return_value=self.rows), check=Mock(), install=install):
            run(root, upgrade=True)
        coat = self.char.material.return_value
        install.assert_called_once_with(root, {'first': self.rows['first']}, self.char.FOLDER13, coat)
        self.lib.save_loaded_asset.assert_called_once_with(last, False)

    def test_invalid_verify_flag_never_starts_an_import(self):
        key = 'CONTENTION_WRECK_VERIFY'
        for value in ('true', '2', ''):
            with patch.dict(os.environ, {key: value}), self.assertRaisesRegex(ValueError, key):
                self.flag(key)
        for value in ('0', '1'):
            with patch.dict(os.environ, {key: value}):
                self.assertEqual(self.flag(key), value == '1')

    def test_late_failure_resumes_from_disk_after_reopen(self):
        run = self.run_import
        rows = {key: {} for key in ('first', 'middle', 'last')}
        coat = self.char.material.return_value
        disk = dict.fromkeys(rows, Mock())
        writes = []

        def load(path):
            mesh = Mock()
            mesh.key = path.rsplit('/', 1)[1]
            mesh.get_material.return_value = disk[mesh.key]
            return mesh

        def save(mesh, _):
            writes.append(mesh.key)
            if len(writes) == 2:
                return False
            mesh.set_material.assert_called_once_with(0, coat)
            disk[mesh.key] = coat
            return True

        self.lib.load_asset.side_effect = load
        self.lib.save_loaded_asset.side_effect = save
        with patch.dict(run.__globals__, records=Mock(return_value=rows), check=Mock()):
            with self.assertRaisesRegex(RuntimeError, 'middle'):
                run(Path('unused'), upgrade=True)
            self.assertEqual(writes, ['first', 'middle'])
            self.assertIs(disk['first'], coat)
            self.assertIsNot(disk['middle'], coat)
            run(Path('unused'), upgrade=True)
            self.assertEqual(writes, ['first', 'middle', 'middle', 'last'])
            self.assertTrue(all(v is coat for v in disk.values()))

    def test_failed_save_stops_the_pass(self):
        self.lib.load_asset.side_effect = [Mock(), Mock()]
        self.lib.save_loaded_asset.return_value = False
        run = self.run_import
        with patch.dict(run.__globals__, records=Mock(return_value=self.rows), check=Mock()):
            with self.assertRaisesRegex(RuntimeError, 'first'):
                run(Path('unused'), upgrade=True)
        self.lib.save_loaded_asset.assert_called_once()
