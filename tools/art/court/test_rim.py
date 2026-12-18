"""Numerical geometry, grading, packing and release checks. No game install."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

import rim_mesh as mesh
from rim_bake import bake, RES, SPAN
from rim_grade import falloff, pack
from rim_shader import SLOTS


class Surface(unittest.TestCase):
    def test_carrier_matches_draw_cut(self):
        points, faces = mesh.grid()
        self.assertEqual(len(set(points)), 841)
        self.assertEqual(len(faces), 1568)
        self.assertEqual({p[0] for p in points}, {i*.25 for i in range(-14, 15)})
        edges = Counter()
        for f in faces:
            a, b, c = (np.array(points[i]) for i in f)
            self.assertEqual(np.cross(b-a, c-a).tolist(), [0., 0., .0625])
            for i, j in zip(f, f[1:]+f[:1]):
                x, y, _ = np.subtract(points[i], points[j])
                self.assertIn(x*y, (0., .0625))  # Before the UE mirror.
                edges[tuple(sorted((i, j)))] += 1
        self.assertEqual(Counter(edges.values()), {1:112, 2:2296})

    def test_grade_grid_and_follow_up(self):
        a = np.arange(-20, 21)*.25
        x, y = a[None, :], a[:, None]
        self.assertEqual(falloff(np.array([0., -1., 2., 2.25])).tolist(), [1., .5, 0., 0.])
        first = -100.*falloff(x)*falloff(y)
        second = first-100.*falloff(x-2.)*falloff(y)
        for big in (True, False):
            z, span, q = pack(first, big)
            self.assertEqual(q.shape, (29, 29))
            self.assertEqual(q[14, 14], 0)
            k = 8 if big else 14
            self.assertGreater(q[14, 14+k], 250 if big else 240)
            _, _, changed = pack(second, big)
            self.assertLess(changed[14, 14+k], 15)
            self.assertEqual(z-span*.5, -100.)
        z, span, q = pack(np.full_like(first, .75), False)
        self.assertEqual((z, span, q.sum()), (.75, 0., 0))
        t = np.zeros_like(first)
        t[20, 20] = t[21, 21] = 40.
        _, _, q = pack(t, False)
        self.assertEqual(q[15, 15], 0)  # Descending diagonal.
        self.assertEqual(q[14, 15], 128)
        self.assertEqual(q[15, 14], 128)
        self.assertEqual(q[16, 16], 255)

    def test_four_original_cuts_fit_and_keep_excavation(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            bake(base)
            with self.assertRaises(FileExistsError):
                bake(base)
            with Image.open(base/'T_RimGrade.png') as ground:
                self.assertEqual((ground.mode, ground.size, ground.getextrema()), ('L', (2048, 1024), (0, 0)))
            with Image.open(base/'T_RimRelief.png') as a, Image.open(base/'T_RimFace.png') as b:
                relief, face = np.array(a), np.array(b)
        self.assertEqual(relief.shape, (1024, 1024, 4))
        self.assertEqual(face.shape, relief.shape)
        y, x = (np.indices((RES, RES))+.5-RES*.5)*SPAN/RES
        radius = np.hypot(x, y)
        masks = []
        for index in range(4):
            row, col = divmod(index, 2)
            rect = np.s_[row*RES:(row+1)*RES, col*RES:(col+1)*RES]
            height, alpha = relief[rect][..., 2:].transpose(2, 0, 1)
            self.assertFalse(height[radius<.1].any())
            self.assertTrue((alpha[radius<.1]==255).all())
            self.assertFalse(alpha[radius>=.744].any())
            for diameter, half in ((1.8, 1.75), (4., 3.5)):
                self.assertLess(radius[alpha>0].max()*diameter/.95+.125, half)
            mask = alpha>=110
            for previous in masks:
                self.assertGreater((mask!=previous).mean(), .035)
            masks.append(mask)
            ring = mask & (radius>.43) & (radius<.56)
            self.assertGreater(height[ring].std(), 30.)
            self.assertGreater(height[ring].max(), 190)
            self.assertGreater(relief[rect][ring, :2].std(), 10.)
            colours = face[rect][ring].mean(axis=0)
            self.assertEqual(colours[0]-colours[2]>24, row==0)
            self.assertEqual(colours[3]>212, row==0)
            self.assertEqual(height[ring].mean()>118, row==0)

    def test_manifest_and_modified_inputs(self):
        pins = json.loads(mesh.MANIFEST.read_bytes())['sha256']
        self.assertEqual(set(pins), set(mesh.BAKE+mesh.INSTALL))
        self.assertEqual(len(pins), 9)
        for value in pins.values():
            self.assertRegex(value, r'^[0-9a-f]{64}\Z')
        self.assertEqual(SLOTS, ('Slot', 'Diameter', 'HitX', 'HitY', 'AxisX', 'AxisY',
                                 'Cut', 'RangeCm', 'Damp', 'Stretch'))
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            manifest = folder/'manifest.json'
            manifest.write_text(json.dumps({'sha256': {k:sha256(k.encode()).hexdigest() for k in pins}}),
                                encoding='utf8')
            with patch.object(mesh, 'MANIFEST', manifest):
                for k in pins:
                    (folder/k).parent.mkdir(exist_ok=True, parents=True)
                    (folder/k).write_bytes(k.encode())
                mesh.check_files(folder)
                (folder/mesh.INSTALL[0]).write_bytes(b'changed')
                mesh.check_files(folder, source_only=True)
                with self.assertRaises(ValueError):
                    mesh.check_files(folder)
                (folder/mesh.BAKE[0]).write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    mesh.check_files(folder, source_only=True)
