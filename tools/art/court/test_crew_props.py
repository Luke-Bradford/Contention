"""Exercise the support weapon handoff without loading Blender."""
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import numpy as np

from crew_check import checked, projection, verify
from crew_rules import geometry, inspect, MODELS


def fixture(points, triangles=None, slot='Kit'):
    buffers = []
    views, accessors = [], []

    def add(vec, kind, values):
        data = values.tobytes()
        views.append(dict(buffer=0, byteOffset=sum(len(x) for x in buffers), byteLength=len(data)))
        buffers.append(data)
        accessors.append(dict(type=vec, count=len(values), bufferView=len(views)-1, componentType=kind))

    if triangles is None:
        triangles = [(0, i, i+1) for i in range(1, len(points)-1)]
        triangles = [v for face in triangles for v in face]
    pts = np.array(points, dtype='<f4')
    add('VEC3', 5126, (pts[:, [0, 2, 1]]*[1, 1, -1]).astype('<f4'))
    add('VEC3', 5126, np.full_like(pts, .57735))
    add('VEC2', 5126, np.zeros((len(pts), 2), dtype='<f4'))
    add('SCALAR', 5125, np.asarray(triangles, dtype='<u4'))
    prim = dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3, material=0)
    doc = dict(nodes=[dict(mesh=0)], meshes=[dict(primitives=[prim])], materials=[dict(name=slot)],
               bufferViews=views, accessors=accessors)
    meta = json.dumps(doc).encode()
    meta += b' '*(-len(meta) % 4)
    content = b''.join(buffers)
    return (struct.pack('<4sIII4s', b'glTF', 2, len(meta)+len(content)+28, len(meta), b'JSON')+meta+
            struct.pack('<I4s', len(content), b'BIN\0')+content)


class CrewProps(unittest.TestCase):
    def setUp(self):
        self.points = np.array([[-.35, 0, .32], [.71, 0, .33], [0, 0, .435],
                                [.49, .2, 0], [.49, -.2, 0], [.11, .4, 0]])
        self.links = dict(muzzle=[.71, 0, .33])

    def test_hash_message_names_file(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch.*crew_kit.json'):
            checked(Path(__file__).with_name('crew_kit.json'), '0'*64)

    def test_handoff_identifies_mislabelled_models_and_changed_geometry(self):
        mesh = fixture(self.points)
        empty = [dict(faction=f, level=i, file='back', original='body', sha256='', original_sha256='')
                 for f in ('adc', 'edp') for i in range(3)]
        models = []
        for f, k, state, pivot in MODELS:
            lods = [dict(file=f'{f}_{k}_{i}.glb', level=i, sha256='', attach_m=self.links,
                         **inspect(mesh, 'carried', 'gpmg', i, self.links)) for i in range(3)]
            models.append(dict(faction=f, family=k, state=state, pivot=pivot, lods=lods))
        def read(path, pin):
            if path.name == 'manifest.json':
                return json.dumps(dict(models=models, textures={}))
            if path.name == 'empty.json':
                return json.dumps(empty)
            return mesh

        with patch('crew_check.checked', side_effect=read):
            model = models[0]
            with patch.dict(model, faction='wrong'):
                with self.assertRaisesRegex(ValueError, 'Expected crew model.*adc.*gpmg'):
                    verify(Path('root'), Path('original'))
            with patch.dict(model['lods'][1], triangles=99):
                with self.assertRaisesRegex(ValueError, 'Geometry or attachment mismatch.*adc_gpmg_1.glb'):
                    verify(Path('root'), Path('original'))
            with patch.dict(model['lods'][2], attach_m=dict(self.links, grip=[1, 0, 0])):
                with self.assertRaisesRegex(ValueError, 'Geometry or attachment mismatch.*adc_gpmg_2.glb'):
                    verify(Path('root'), Path('original'))

    def test_roster(self):
        self.assertEqual(len(set(MODELS)), 7)
        self.assertEqual({(f, k) for f, k, state, pivot in MODELS if state == 'deployed' and pivot == 'ground'},
                         {('adc', 'gpmg'), ('edp', 'gpmg'), ('edp', 'atgm_command')})
        self.assertIn(('adc', 'atgm_light', 'carried', 'shoulder'), MODELS)
        pins = json.loads(Path(__file__).with_name('crew_kit.json').read_bytes())
        self.assertEqual(set(pins), {'backs', 'props'})
        for pin in pins.values():
            self.assertRegex(pin, r'^[0-9a-f]{64}$')

    def test_axes_contact_and_origin(self):
        mesh = fixture(self.points)
        np.testing.assert_allclose(geometry(mesh)[0], self.points)
        self.assertEqual(inspect(mesh, 'deployed', 'gpmg', 2, self.links)['triangles'], 4)
        for shape in (self.points+[0, 0, .01], self.points[:-1], self.points*[1, .5, 1]):
            with self.assertRaises(ValueError):
                inspect(fixture(shape), 'deployed', 'gpmg', 2, self.links)
        with self.assertRaisesRegex(ValueError, 'muzzle'):
            inspect(mesh, 'deployed', 'gpmg', 2, dict(muzzle=[-.36, 0, .3]))

    def test_damaged_payloads(self):
        for data in (fixture(self.points)[:-1], fixture(self.points, slot='Default'),
                     fixture(self.points, (0, 1, 2)), fixture(self.points, (0, 1, 6)), fixture(self.points+[0, float('nan'), 0])):
            with self.assertRaises(ValueError):
                geometry(data)

    def test_camera_distance_and_heading(self):
        near = projection(self.points, 40, 0)
        far = projection(self.points, 150, 0)
        self.assertGreater(near[3, 0], 0)
        self.assertLess(near[4, 0], 0)
        self.assertAlmostEqual(near[3, 0], -near[4, 0])
        self.assertLess(projection(self.points, 40, 180)[3, 0], 0)
        self.assertGreater(np.ptp(near[:, 0]), 2*np.ptp(far[:, 0]))
