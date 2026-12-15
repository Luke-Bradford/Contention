import unittest
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

from vale_buildings import fit, deflection, profile, spanning_roof
from vale_outer import package
from vale_review import STUDY, gallery, verify, verify_wear


class Buildings(unittest.TestCase):
    def setUp(self):
        self.base = np.array([[0, 0, 0], [12, 6, 9]], float)
        self.tile = np.array([(x, y, z) for x in range(13)
                              for y, z in [(0, 6), (3, 9), (6, 6)]], float)

    def test_fit(self):
        rec = fit('west_7', self.base, self.tile)
        self.assertEqual(rec['axis'], 0)
        self.assertEqual(len(rec['gutters']), 3)
        self.assertGreater(len(rec['caps']), 20)
        _, left, right = rec['gutters']
        self.assertAlmostEqual(right[0][0]-left[-1][0], rec['gap_m'], delta=.00011)
        self.assertLess(left[-1][2], left[-2][2]-.19)
        rotated = fit('west_7', self.base[:, [1, 0, 2]], self.tile[:, [1, 0, 2]])
        self.assertEqual(rotated['axis'], 1)
        self.assertEqual(len(rotated['gutters']), 3)

    def test_sag(self):
        rec = fit('west_3', self.base, self.tile)
        pts = np.array([[6, 3, 0], [6, 3, 3], [6, 3, 9], [0, 3, 9]])
        floor, sill, ridge, end = deflection(pts, rec)
        self.assertEqual(floor, 0)
        self.assertEqual(sill, 0)
        self.assertLess(ridge, end-.09)
        self.assertEqual(profile('west_3'), profile('west_3'))
        self.assertNotEqual(profile('west_3'), profile('west_7'))

    def test_continuous_backing(self):
        self.assertTrue(spanning_roof(False, ['Brick.002', 'Sheet.001']))
        self.assertTrue(spanning_roof(False, ['ProfileSheet.003']))
        self.assertTrue(spanning_roof(False, ['SheetMetal']))
        self.assertTrue(spanning_roof(True, ['ClayTile']))
        self.assertFalse(spanning_roof(False, ['RubbleStone', 'RoofSlate']))

    def test_unsuitable_roof(self):
        for tile in (self.tile[:0], self.tile[:6]):
            rec = fit('store', self.base, tile)
            self.assertFalse(rec['gutters'] or rec['caps'])
        with self.assertRaises(ValueError):
            fit('bad', self.base*np.nan, self.tile)
        with self.assertRaises(ValueError):
            fit('bad', self.base, self.tile*np.nan)


class Comparison(unittest.TestCase):
    def test_study(self):
        self.assertEqual(set(STUDY), {'survey', 'map_sha256_crlf', 'map_sha256_lf', 'grade_rg32f_sha256',
                                      'records_sha256', 'cameras', 'battle', 'steps'})
        self.assertEqual(len(STUDY['battle']), 5)
        self.assertEqual(len(STUDY['cameras']), 4)
        self.assertEqual(len(STUDY['steps']), 5)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            photo = root/'ref.jpg'
            photo.touch()
            rows = [dict(id=ref, photo=photo.name, author='Photographer', license='CC BY',
                         source='https://example.org', license_url='https://creativecommons.org')
                    for _, ref, _ in STUDY['cameras'].values()]
            (root/'credits.json').write_text(json.dumps(rows), encoding='utf-8')
            with self.assertRaises(FileNotFoundError):
                gallery(root, root)
            for key in ['before', *STUDY['steps']]:
                (root/key).mkdir()
                for shot in STUDY['cameras']:
                    (root/key/(shot+'.png')).touch()
            gallery(root, root)
            page = (root/'index.html').read_text(encoding='utf-8')
            self.assertIn(photo.as_uri(), page)
            self.assertNotIn('STUDY_DATA', page)

            with self.assertRaises(FileNotFoundError):
                gallery(root, root, root)
            for name in STUDY['battle']:
                (root/(name+'.png')).touch()
                for step in STUDY['steps']:
                    out = root/'matched'/step
                    out.mkdir(parents=True, exist_ok=True)
                    (out/(name+'.png')).touch()
            gallery(root, root, root)
            self.assertIn((root/'vale_01_village_40.png').as_uri(),
                          (root/'index.html').read_text(encoding='utf-8'))

    def test_fallback_models(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'maps/brodek_vale').mkdir(parents=True)

            def write(name, value):
                data = value if isinstance(value, bytes) else json.dumps(value).encode()
                (root/name).write_bytes(data)
                return sha256(data).hexdigest()

            models, homes, weather, features = {}, {}, {}, []
            for key, n in [('village_cottage', 4), ('village_barn', 9)]:
                name = 'SM_'+key
                wall = [[1, 2], [1, 6], [7, 6], [7, 2]]
                rec = dict(name=name, size=[8, 5, 7], slots=['Stone'], building_id=key,
                           centroid_map_m=[4.000001, 4], polygon_map_m=wall, pivot_m=[0, 0, 0], plan={})
                homes[name] = dict(record=write(name+'.json', rec), fbx=write(name+'.fbx', b'mesh'),
                                   readback=[{}, {}])
                masks = [key+'_'+layer+'.png' for layer in ('Rain', 'Coat')]
                weather[key] = dict(plan={}, masks={f: write(f, b'mask') for f in masks})
                for i in range(n):
                    plot = key+str(i)
                    models[plot] = dict(source=key, offset=[10*i, 0])
                    features.append(dict(id=plot, type='building', polygon=[[x+10*i, y+.000001] for x, y in wall]))
            write('homes.json', homes)
            write('small_weather.json', weather)
            write('maps/brodek_vale/map.json', dict(id='brodek_vale', features=features))
            write('layout.json', dict(models=models))
            before = set(root.iterdir())
            with patch.object(Path, 'write_bytes', side_effect=[4, OSError('full')]):
                with self.assertRaisesRegex(OSError, 'full'):
                    package(root, root, root/'ready')
            self.assertEqual(set(root.iterdir()), before)
            package(root, root, root/'ready')
            with self.assertRaises(FileExistsError):
                package(root, root, root/'ready')
            self.assertEqual(json.loads((root/'ready/SM_village_barn.json').read_bytes())['footprint_m'], [6, 4])
            models['village_barn1']['offset'][0] += 1
            write('layout.json', dict(models=models))
            with self.assertRaisesRegex(ValueError, 'footprint'):
                package(root, root, root/'bad')
            write('SM_village_cottage.fbx', b'changed')
            with self.assertRaisesRegex(ValueError, 'Stale'):
                package(root, root, root/'bad')
            self.assertFalse((root/'bad').exists())

    def test_pinned_artifacts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = root/'map.json'
            data = b'{"id":"brodek_vale","features":[{"type":"building","id":"west_3"}]}\n'
            plan.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'Different Vale map'):
                verify(root, plan)
            key = sha256(data).hexdigest()
            raw = sha256(b'grade').hexdigest()
            rec = dict(map_sha256=key, sha256=raw)
            doc = root/'ground.json'
            doc.write_text(json.dumps(dict(rec, albedo=dict(file='paint', sha256=raw))), encoding='utf-8')
            with patch.dict(STUDY, map_sha256_lf=key, map_sha256_crlf=key, grade_rg32f_sha256=raw,
                            records_sha256={doc.name: sha256(doc.read_bytes()).hexdigest()}):
                wear = root/'wear.json'
                for bad, reason in [({}, 'survey'), (rec, 'IDs'), (dict(rec, buildings={'west_3': {}}), 'controls')]:
                    wear.write_text(json.dumps(bad), encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, reason):
                        verify_wear(root, plan)
                art = fit('west_3', np.array([[0, 0, 0], [1, 2, 3]], float), np.empty((0, 3)))
                wear.write_text(json.dumps(dict(rec, buildings={'west_3': art})), encoding='utf-8')
                verify_wear(root, plan)
                for value in (b'wrong', b'grade'):
                    with ZipFile(root/'grade.zip', 'w') as z:
                        z.writestr('grade.json', json.dumps(rec))
                        z.writestr('grade.rg32f', value)
                    if value == b'wrong':
                        with self.assertRaisesRegex(ValueError, 'Grade'):
                            verify(root, plan)
                (root/'paint').write_bytes(b'wrong')
                with self.assertRaisesRegex(ValueError, 'albedo'):
                    verify(root, plan)
                (root/'paint').write_bytes(b'grade')
                verify(root, plan)
                doc.write_bytes(b'wrong')
                with self.assertRaisesRegex(ValueError, 'ground.json'):
                    verify(root, plan)
