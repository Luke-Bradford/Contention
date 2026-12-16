"""Check both published profiles and exercise simplification without Blender or private meshes."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from court import wreck_shape as shape


class WreckProfiles(unittest.TestCase):
    def test_cluster(self):
        # Two disconnected vertices in the same cell, with different linear paint.
        xyz = np.array([[0., 0., 0.], [0., 0., .03], [1., 0., 0.], [0., 1., 0.]])
        paint = np.array([[.2, .4, .8], [.6, .6, .2], [0., 0., 0.], [1., 1., 1.]])
        indices = np.array([[0, 2, 3], [1, 2, 3]])
        points, faces, colour = shape.cluster(xyz, indices, paint, .1)
        self.assertEqual(points.shape, (3, 3))
        self.assertTrue(np.array_equal(faces[0], faces[1]))
        first = faces[0, 0]
        self.assertTrue(np.allclose(points[first], [0., 0., .015]))
        self.assertTrue(np.allclose(colour[first], [.4, .5, .5]))
        with self.assertRaises(ValueError):
            shape.cluster(xyz, indices, paint, 0)

    def test_winding(self):
        # The tip crosses the AB edge when it merges with its neighbours.
        xyz = np.array([[-1., 0., 0.], [1., 0., 0.], [.0, .01, 0.], [0., -.04, 0.]])
        points, faces, _ = shape.cluster(xyz, np.array([[0, 1, 2]]), xyz, .1)
        a, b, c = points[faces[0]]
        self.assertGreater(np.cross(b-a, c-a)[2], 0.)

    def test_depth(self):
        a = np.array([0., 4., 5., 6.])
        b = np.array([1., 0., 5., 6.5])
        self.assertEqual(shape.compare(a, b), dict(union_px=4, shared_px=2, iou=.5, depth_p95_m=.475))
        for bad in (b[:2], b*0, -b, np.full_like(b, np.nan)):
            with self.assertRaises(ValueError):
                shape.compare(a, bad)
        hit = dict(union_px=4000, shared_px=3990, iou=.9975, depth_p95_m=.08)
        views = dict.fromkeys(shape.VIEWS, hit)
        with self.assertRaises(ValueError):
            shape.report(40, {0: hit})
        for bad in (dict(iou=.7), dict(depth_p95_m=3.), dict(iou=float('nan')), dict(shared_px=0)):
            with self.assertRaises(ValueError):
                shape.report(150, {**views, 0: {**hit, **bad}})

    def test_published_study(self):
        pins = json.loads(Path(shape.__file__).with_name('wreck_lod.json').read_bytes())
        self.assertEqual((pins['source'], pins['source_sha256'], pins['sidecar_sha256']),
                         (shape.NAME, shape.SOURCE, shape.META))
        self.assertEqual((pins['source_triangles'], pins['width_px']), (637769, 1920))
        self.assertEqual([i['height_m'] for i in pins['levels']], [40, 150])
        sockets = pins['levels'][0]['asset']['attach_m']
        self.assertEqual(set(sockets), {'fire', 'smoke', 'hatches'})
        self.assertEqual(len(sockets['hatches']), 3)
        for level in pins['levels']:
            h = level['height_m']
            step, target = shape.LEVELS[h]
            self.assertEqual(step, level['cell_m'])
            views = {int(a): v for a, v in level['measurements'].items()}
            shape.report(h, views)
            for v in views.values():
                self.assertEqual(round(v['shared_px']/v['union_px'], 5), v['iou'])
            asset = level['asset']
            self.assertEqual(asset['name'], shape.NAME+'_view'+str(h))
            self.assertTrue(0 < asset['triangles'] <= target)
            self.assertEqual(asset['attach_m'], sockets)
            self.assertEqual(asset['slots'], ['BurntSteel'])
            self.assertEqual(asset['front'], '-Y')
            self.assertEqual(asset['units'], 'metres')
            self.assertRegex(asset['sha256'], '^[0-9a-f]{64}$')
            lo, hi = map(np.array, asset['bounds'])
            self.assertTrue(np.allclose(hi-lo, asset['size']))

    def test_source_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            mesh = root/(shape.NAME+'.fbx')
            meta = root/(shape.NAME+'.json')
            mesh.write_bytes(b'mesh')
            digest = sha256(mesh.read_bytes()).hexdigest()
            rec = dict(name=shape.NAME, sha256=digest, state='burnt', unit='adc_mbt', front='-Y',
                       units='metres', slots=['BurntSteel'], triangles=637769)
            meta.write_text(json.dumps(rec))
            with patch.object(shape, 'SOURCE', digest), patch.object(shape, 'META', sha256(meta.read_bytes()).hexdigest()):
                self.assertEqual(shape.verify(root, rec), mesh)
                with self.assertRaisesRegex(ValueError, 'sidecar'):
                    shape.verify(root, dict(rec, attach_m={}))
                meta.write_bytes(b'{}')
                with self.assertRaisesRegex(ValueError, 'sidecar'):
                    shape.verify(root, rec)
                mesh.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'mesh'):
                    shape.verify(root, rec)
