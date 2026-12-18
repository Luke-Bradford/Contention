"""Fallen-roof contacts, orientation and fire volume packing."""
import re
import unittest

import numpy as np

from gable import FUELS, PARAMS, ROOFS, STRETCH, box, check_offset, sources
from gable_bake import SIZE, downsample, section, slices, transfer
from gable_shader import CODE, literal
from gable_bed import N, anchors, contact, heights


class RafterFire(unittest.TestCase):
    def test_shader_literals_are_finite_and_fixed_point(self):
        for value in (0, .45, -.25, 1., 1e-9, -1e12):
            text = literal(value)
            self.assertNotIn('e', text.lower())
            self.assertIn('.', text)
            self.assertEqual(float(text), value)
        for invalid in (np.inf, -np.inf, np.nan):
            with self.assertRaises(ValueError):
                literal(invalid)

    def test_shader_matches_both_proxies(self):
        line = next(s for s in CODE.splitlines() if s.startswith('float3 extent'))
        extents = [tuple(map(float, v.split(','))) for v in re.findall(r'float3\(([^)]+)\)', line)]
        origins = re.search(r'extent\.z\+\(sag \? ([-.0-9]+) : ([-.0-9]+)\)', CODE)
        stretches = re.search(r'float stretch = sag \? ([-.0-9]+) : ([-.0-9]+);', CODE)
        self.assertIsNotNone(stretches)
        self.assertIsNotNone(origins)
        self.assertEqual(len(extents), 2)
        for i, name in enumerate(ROOFS):
            centre, extent = box(name)
            kind = name.rsplit('_', 1)[1]
            self.assertEqual(float(stretches.group(1+i//3)), STRETCH[kind])
            self.assertEqual(extents[i//3], extent)
            self.assertEqual(float(origins.group(1+i//3)), centre[2])

    def test_missing_surface_or_excessive_embedding(self):
        for d in (-.08, 0., .035):
            check_offset(d)
        for d in (-.081, .036, np.inf, -np.inf, np.nan):
            with self.assertRaises(ValueError):
                check_offset(d)

    def test_axis_order_and_mirroring(self):
        self.assertEqual(PARAMS, ('Cycle', 'Fire', 'MirrorFire', 'RoofTile'))
        for tile, name in enumerate(ROOFS):
            (cx, cy, _), (dx, dy, _) = box(name)
            self.assertLess(abs(cx)+dx*.5, 2.)
            self.assertLess(abs(cy)+dy*.5, 2.)
            for mirror in (False, True):
                for (x, y), (a, b, _) in zip(sources(name, mirror), FUELS):
                    u, v = (x-cx)/dx, (y-cy)/dy
                    if tile < 3:
                        u, v = v, -u
                    self.assertAlmostEqual((-u if mirror else u)*3.2, a)
                    self.assertAlmostEqual(v*2.4, b)
        with self.assertRaises(ValueError):
            box('intact')

    def test_stacked_timbers_and_hole(self):
        square = np.array([[[-4, -4, 0], [4, -4, 0], [4, 4, 0]],
                           [[-4, -4, 0], [4, 4, 0], [-4, 4, 0]]], float)
        tops = square.copy()
        tops[:, :, 2] = .29
        tops[:, :, 0] -= 5.
        vertical = np.array([[[-1, 0, 0], [-1, 0, 1], [-1, 1, .1]]])
        h = heights(np.vstack((tops, square, vertical)), ROOFS[0])
        self.assertAlmostEqual(h[:, :N//2].min(), .29)
        self.assertEqual(h[:, -1].max(), 0.)
        lods = np.stack((h, h, h))
        lods[:, 2, 2] = -np.inf
        self.assertEqual(contact(lods)[2, 2], contact(lods)[1, 2])
        with self.assertRaises(ValueError):
            contact(np.full_like(lods, -np.inf))
        for bad in (np.nan, np.inf):
            lods[:, 2, 2] = bad
            with self.assertRaises(ValueError):
                contact(lods)
        for x in (0, N-1):
            for y in (0, N-1):
                patch = np.zeros_like(lods)
                patch[:, x, y] = .5
                patch[:, -1-x, y] = -np.inf
                patch[:, x, -1-y] = -np.inf
                filled = contact(patch)
                self.assertEqual(filled[-1-x, y], 128)
                self.assertEqual(filled[x, -1-y], 128)

    def test_no_missing_or_displaced_base_across_lods(self):
        for name in ROOFS:
            lods = np.zeros((3, N, N))
            lods[0] = .05
            bed = contact(lods)
            self.assertEqual(len(anchors(name, lods, bed)[1]), 6)
            for bad in (-np.inf, .12):
                lods[1, :, :] = bad
                with self.assertRaises(ValueError):
                    anchors(name, lods, bed)

    def test_faces_and_energy(self):
        f = transfer(np.ones(SIZE+(3,), 'f'))
        for i in range(3):
            self.assertFalse(f.take((0, -1), axis=i).any())
        self.assertGreater(f[..., 0].max(), 0.)
        self.assertLessEqual(f.max(), 1.)
        with self.assertRaises(ValueError):
            downsample(np.empty((1, 2, 3)))

    def test_ue_slice_order(self):
        grid = np.zeros(tuple(4*n for n in SIZE)+(4,), 'u1')
        for i in range(64):
            grid[section(i)][9, 25, 27, 1] = i+1
        atlas = slices(grid)
        self.assertEqual(atlas.shape, (1536, 4096, 4))
        for i in range(64):
            z = (i//16)*32+27
            self.assertEqual(atlas[(z//16)*192+(i//4 % 4)*48+25, (z % 16)*256+i%4*64+9, 1], i+1)
        with self.assertRaises(ValueError):
            section(64)
