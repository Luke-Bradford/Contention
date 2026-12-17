"""Public tests for the cut lists and the hinged and broken variants, without the private GLBs."""
import json
from pathlib import Path
import unittest

import numpy as np

from door_geometry import DOORS, hinge, masks, panels, surfaces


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


if __name__ == '__main__':
    unittest.main()
