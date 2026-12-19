"""Public tests for the cut lists and the hinged and broken variants, without the private GLBs."""
import json
from pathlib import Path
import unittest

import numpy as np

from door_lods import screen_sizes
from door_geometry import DOORS, check_assembly, hinge, masks, panels, surfaces


def sheet(x, y, z, width, height):
    p = np.array([[x, y, z], [x+width, y, z], [x+width, y, z+height], [x, y, z+height]])
    f = np.ones((2, 3, 12))
    f[:, :, :3] = p[[[0, 1, 2], [0, 2, 3]]]
    return f


class DoorTests(unittest.TestCase):
    def test_release_partition(self):
        rows = json.loads(Path(__file__).with_name('door_faces.json').read_bytes())
        self.assertEqual(set(rows), {f'{u}_ltv_{state}_lod{i}' for u in ('adc', 'edp')
                                    for state in ('intact', 'damaged') for i in range(3)})
        for name, row in rows.items():
            self.assertRegex(row['sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(set(row['doors']), set(DOORS))
            occupied = set()
            for key, ranges in row['doors'].items():
                for a, b in ranges:
                    self.assertTrue(0 <= a < b)
                    self.assertTrue(occupied.isdisjoint(range(a, b)))
                    occupied.update(range(a, b))
                if 'intact' in name:
                    a, b = row['glazing'][key]
                    self.assertEqual(b-a, 4 if name.endswith('0') else 2)
                    self.assertTrue(any(lo <= a-16 and hi >= b for lo, hi in ranges))

    def test_overlap_rejected(self):
        row = dict(doors={k: [[0, 2]] for k in DOORS})
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            masks(sheet(-.9, -1., 1.14, 1.63, .52), row)

    def test_panel_fails_locally(self):
        for key in DOORS:
            pin = hinge(key)
            lower = sheet(pin[0]-1.46, pin[1], 1.14, 1.46, .53)
            trim = sheet(pin[0]-.13, pin[1], 1.68, .03, .45)
            window = sheet(pin[0]-1.3, pin[1]*.94, 1.79, .98, .33)
            model = np.concatenate([lower]+[trim]*8+[window])
            if pin[1] > 0:
                model = model[:, ::-1]
            mask = np.ones(len(model), bool)
            row = dict(glazing={key: [18, 20]})
            parts = panels(model, mask, row, key, 1)
            solid = surfaces(parts['whole'], key, True)
            broken = surfaces(parts['broken'], key, False)
            bent = surfaces(parts['bent'], key, False)
            self.assertTrue(mask.all())
            np.testing.assert_allclose(solid['glass']+pin, model[-2:, :, :3])
            np.testing.assert_allclose(solid['plate'], broken['plate'])
            with self.assertRaises(ValueError):
                surfaces(parts['broken'], key, True)
            fixed = np.abs(solid['plate'][:, :, 0]) < .01
            np.testing.assert_allclose(bent['plate'][fixed], solid['plate'][fixed])
            self.assertTrue((bent['plate'][~fixed, 2] < solid['plate'][~fixed, 2]-.09).all())
            self.assertTrue((bent['plate'][~fixed, 1]*np.sign(pin[1]) > .12).all())

    def test_screen_sizes_keep_the_switch_distance(self):
        for radius in (100., 125., 141.):
            first, mid, far = screen_sizes(radius, 318.)
            self.assertEqual(first, 1.)
            self.assertAlmostEqual(radius/mid, 318./.3)
            self.assertAlmostEqual(radius/far, 318./.12)
        for args in ((0., 100.), (100., 100.), (101., 100.), (3., np.inf), (np.nan, 4.)):
            with self.assertRaises(ValueError):
                screen_sizes(*args)

    def test_cabin_join_preserves_every_ordered_triangle(self):
        base = sheet(0., .6, .7, 1., .5)[:, :, :3]
        doors = np.concatenate([base+k for k in (2., 5., 7., 11.)])
        wheels = np.array([[1., .2, .3, 0.], [1., .2, .3, 0.]])
        for i in range(3):
            full = np.concatenate([base[:i], doors, base[i:]])
            self.assertEqual(check_assembly(full, base, doors, wheels, wheels), 0.)
            altered = full.copy()
            altered[i, 0, 2] += .000001
            self.assertLess(check_assembly(altered, base, doors, wheels, wheels), .000002)
            for bad in (full[:-1], full[::-1], full[:, ::-1], full+.001, full*np.nan):
                with self.assertRaises(ValueError):
                    check_assembly(bad, base, doors, wheels, wheels)
            for bad in (wheels[:-1], wheels+.001, wheels*np.nan):
                with self.assertRaises(ValueError):
                    check_assembly(full, base, doors, bad, wheels)

    def test_closed_hull_release(self):
        index = json.loads(Path(__file__).with_name('closed_release.json').read_bytes())
        self.assertEqual(index['doors'], '93e576b0f6e8138ab734a80a91458d58f1f271e0c4b691e0190581a2093eed2c')
        files = index['files']
        counts = {'adc_ltv_closed_intact': (37468, 16492, 4044), 'adc_ltv_closed_damaged': (36824, 16122, 4078),
                  'edp_ltv_closed_intact': (37788, 16964, 4172), 'edp_ltv_closed_damaged': (37124, 16594, 4206)}
        self.assertEqual(set(files), {f'{stem}_lod{i}.fbx' for stem in counts for i in range(3)})
        for stem, triangles in counts.items():
            for i, n in enumerate(triangles):
                entry = files[f'{stem}_lod{i}.fbx']
                self.assertEqual(entry['triangles'], n)
                self.assertRegex(entry['sha256'], r'^[a-f0-9]{64}$')
                low, high = np.array(entry['bounds_cm'])
                self.assertTrue(np.all(high > low))
                self.assertLess(abs(low[2]), 5.)


if __name__ == '__main__':
    unittest.main()
