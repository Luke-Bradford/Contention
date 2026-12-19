"""Asset-free coverage of the bent steel finish."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from crease import KEYS, MASK_PIN, PIN, POSES, SIDES, SIZE, bindings, check_destination, checked, paint_width, records, width
from crease_check import blocked, camera, outside, screen
from crease_bake import field


class Fold(unittest.TestCase):
    def test_one_sheet_for_each_bent_panel(self):
        entries = list(bindings())
        self.assertEqual(len(entries), 32)
        self.assertEqual(len(dict.fromkeys(row[0] for row in entries)), 32)
        for side in SIDES:
            for key in KEYS:
                expected = {(f'SM_{side}_ltv_{pose}{key}_bent', 'char' if pose else side) for pose in POSES}
                self.assertEqual({(n, s) for n, s, p in entries if p == side+'_'+key}, expected)
        with self.assertRaises(ValueError):
            records(b'{}')

    def test_keep_both_deliveries_separate(self):
        static = '/Game/Bench/Court/Crease'
        check_destination('/Game/Bench/Court/Dent', static)
        for path in (static, '/Game/bench/court/crease', '', '/Game', '/Game/Bad/../Crease',
                     '/Game/Bad\n', '/Other/Folder', '/Game/Bad//Kit'):
            with self.assertRaises(ValueError):
                check_destination(path, static)

    def test_paint_uses_the_unbent_panel_span(self):
        for name, _, pattern in bindings():
            self.assertEqual(paint_width(pattern), 160. if '_front_' in name else 138.)
        for bad in ('', 'pos_rear', 'edp_pos_front_bent'):
            with self.assertRaises(ValueError):
                paint_width(bad)

    def test_blocked_mark_requires_metal_between_surface_and_eye(self):
        for h in (40, 150):
            for sign in (-1, 1):
                for wreck in (False, True):
                    def point(x, y, z):
                        return (-y, x, z) if wreck else (x, y, z)

                    q = [point(x, 0., z) for x, z in [(-160, -26), (0, -26), (0, 26), (-160, 26)]]
                    for u, v in ((.25, .75), (.75, .25)):
                        x, z = -160*(1-u), 52*v-26
                        for depth in (-2., 0., .01, 2., 50000.):
                            tri = [point(x+a, sign*depth, z+b) for a, b in [(-9, -9), (9, -9), (0, 12)]]
                            for ids in ([2, 0, 1], [0, 2, 1]):
                                self.assertEqual(blocked(q, h, sign, wreck, u, v, tri, ids), depth == 2.)
                                self.assertFalse(blocked(q, h, sign, wreck, 1-u, v, tri, ids))
                    with self.assertRaises(ValueError):
                        blocked(q, h, sign, wreck, .5, .5, [], [])

    def test_release_matches_the_loader(self):
        release = json.loads(Path(__file__).with_name('crease_release.json').read_bytes())
        self.assertEqual(release['path'], 'Saved/Court/Crease907')
        self.assertEqual(release['plates'], PIN)
        files = release['sha256']
        self.assertTrue(all(len(s) == 64 and bytes.fromhex(s) for s in files.values()))
        names = [f'T_Fold_{s}_{k}' for s in SIDES for k in KEYS]
        slots = ['MI_'+name[3:] for name, _, _ in bindings()]
        assets = names+slots+['M_Fold_adc', 'M_Fold_edp', 'M_Fold_char']
        masks = {name+'.png': files[name+'.png'] for name in names}
        install = {f'Install/Content/Bench/Court/Crease/{n}.uasset' for n in assets}
        self.assertEqual(set(files), install | masks.keys() | {'crease.json'})
        doc = json.dumps({'plates': PIN, 'files': masks}, indent=2)+'\n'
        self.assertEqual(files['crease.json'], MASK_PIN)
        self.assertEqual(sha256(doc.encode()).hexdigest(), MASK_PIN)

    def test_scored_release(self):
        release = json.loads(Path(__file__).with_name('dent_release.json').read_bytes())
        self.assertEqual(release['path'], 'Saved/Court/Dent907')
        self.assertEqual((release['plates'], release['crease']), (PIN, MASK_PIN))
        masks = [f'T_Fold_{s}_{k}' for s in SIDES for k in KEYS]
        slots = ['MI_'+name[3:] for name, _, _ in bindings()]
        names = masks+slots+['M_Scored_adc', 'M_Scored_edp', 'M_Scored_char']
        files = release['sha256']
        self.assertEqual(set(files), {f'Install/Content/Bench/Court/Dent/{n}.uasset' for n in names})
        self.assertTrue(all(len(bytes.fromhex(s)) == 32 for s in files.values()))

    def test_refuse_substitution_before_import(self):
        folder = Path('private')
        payloads = {'T_Fold_'+p+'.png': p.encode() for _, _, p in bindings()}
        files = {name: sha256(b).hexdigest() for name, b in payloads.items()}
        doc = json.dumps({'plates': PIN, 'files': files}).encode()
        payloads['crease.json'] = doc
        with patch.object(Path, 'read_bytes', lambda path: payloads[path.name]):
            with self.assertRaisesRegex(ValueError, 'Changed crease pack'):
                checked(folder)
            with patch('crease.MASK_PIN', sha256(doc).hexdigest()):
                self.assertEqual(checked(folder), sorted(files))
                payloads['T_Fold_adc_neg_front.png'] = b'wrong'
                with self.assertRaisesRegex(ValueError, 'T_Fold_adc_neg_front'):
                    checked(folder)

    def test_project_both_exterior_faces_and_verify_wreck_yaw(self):
        q = [(-160., 0., -20.), (0., 0., -20.), (0., 0., 32.), (-160., 0., 32.)]
        self.assertEqual(width(q), 160.)
        for h in (40, 150):
            for sign in (-1, 1):
                original = screen(q, h, sign, False)
                wreck = screen([(-y, x, z) for x, y, z in q], h, sign, True)
                self.assertEqual(original, wreck)
                self.assertLess(sign*original[0][0], 0.)
                self.assertGreater(original[0][1], 0.)
                self.assertFalse(outside(0., 0., original, 0.))
                self.assertTrue(outside(0., -40., original, 2.))
                x, y = original[0]
                self.assertFalse(outside(x-sign, y+1., original, 2.))
                self.assertTrue(outside(x-5.*sign, y+5., original, 2.))
        with self.assertRaises(ValueError):
            camera(0)

    def test_pressure_along_fold_and_broken_paint(self):
        hashes = set()
        w, h = SIZE
        y, x = np.mgrid[:h, :w]
        distance = np.abs((x+.5)/w-(y+.5)/h)
        interior = (x > .14*w) & (x < .86*w) & (y > .12*h) & (y < .88*h)
        centre = interior & (distance < .045)
        wings = interior & (distance > .25)
        for _, side, pattern in bindings():
            if side == 'char':
                continue
            span = 158. if pattern.endswith('front') else 135.
            a = field(pattern, span)
            self.assertEqual(a.shape, (h, w, 4))
            self.assertTrue(np.isfinite(a).all() and a.min() >= 0 and a.max() <= 1)
            np.testing.assert_array_equal(a, field(pattern, span))
            hashes.add(sha256(a.tobytes()).digest())
            slope = a[:, :, :2]-.5
            steel, soot = a[:, :, 2], a[:, :, 3]
            self.assertGreater(soot[centre].mean(), soot[wings].mean()+.32)
            self.assertGreater(np.abs(slope[centre]).mean(), np.abs(slope[wings]).mean()*3)
            self.assertTrue(.025 < steel.mean() < .12)
            self.assertLess(steel[wings].mean(), .03)
        self.assertEqual(len(hashes), 8)
