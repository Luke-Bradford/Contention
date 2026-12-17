"""CPU checks for the pinned Vale damage set, without private art or Blender."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import vale_break as kit
from vale_break_film import BEDS, COUNT, CUTS, RATE, add_clip, events, mix


class Breakup(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((kit.HERE/'vale_break.json').read_bytes())
        self.parts = self.data['parts']

    def test_release(self):
        hull = json.loads((kit.HERE/'vale_hauler.json').read_bytes())['states'][0]
        self.assertEqual(self.data['hull_sha256'], hull['sha256'])
        self.assertEqual(self.data['unit'], hull['unit'])
        self.assertEqual(len({row['sha256'] for row in self.parts.values()}), 10)
        self.assertEqual({key: row['triangles'] for key, row in self.parts.items()}, dict(
            body=9992, burnt=9992, door=383, mirror=68, pane=28, wheels=19416,
            wheels_far=6152, tilt=2931, split=2457, spent=1381))
        for key, row in self.parts.items():
            self.assertEqual(row['part'], key)
            self.assertEqual(row['unit'], hull['unit'])
            self.assertEqual((row['front'], row['units'], row['slots']), ('-Y', 'metres', ['ContactPaint']))
            self.assertEqual(row['name'], 'SM_edp_contact_'+key)
            lo, hi = np.array(row['bounds'])
            np.testing.assert_allclose(hi-lo, row['size'])
            self.assertTrue(np.all(hi > lo))
            if key not in ('mirror', 'door'):
                self.assertEqual(row['bind_m'], [0., 0., 0.])

    def test_surface_anchors(self):
        self.assertEqual(self.data['sites'], kit.sites())
        self.assertEqual(set(kit.sites()), {'pane', 'mirror', 'door', 'fire'})
        for key, point in kit.sites().items():
            x, y, z = point['local_m']
            np.testing.assert_allclose(point['ue_cm'], [-100*y, -100*x, 100*z])
            if key == 'fire':
                continue
            row = self.parts[key]
            lo, hi = np.array(row['bounds'])+row['bind_m']
            self.assertTrue(np.all(lo <= point['local_m']) and np.all(hi >= point['local_m']))

    def test_window_break(self):
        p = np.array([[1.046, -2.84, 2.19], [1.046, -1.16, 2.19], [1.046, -1.16, 2.87],
                      [1.046, -2.59, 2.88]])
        pane = (p, np.array([[0, 1, 2], [0, 2, 3]]), np.ones_like(p))
        pieces, frame = kit.window(pane, [True, True])
        self.assertEqual((len(pieces), len(frame)), (14, 18))

        def area(mesh):
            verts, triangles, _ = mesh
            a, b, c = verts[triangles].transpose(1, 0, 2)
            normal = np.cross(b-a, c-a)
            self.assertTrue((normal[:, 0] > 0).all())
            return normal[:, 0].sum()/2

        self.assertAlmostEqual(sum(map(area, pieces+frame[4:])), area(pane), places=6)
        for shard, tooth in zip(pieces, frame[4:], strict=True):
            np.testing.assert_array_equal(shard[0][[1, 3, 2]], tooth[0])
        p[0, 0] += .02
        with self.assertRaisesRegex(ValueError, 'window'):
            kit.window(pane, [True, True])

    def test_damage_order(self):
        def triangles(key):
            return sum(len(t) for _, t, _ in kit.stays(key))
        self.assertEqual([triangles(k) for k in kit.COVERS], [600, 600, 600])
        skin = kit.box((-1., -.5, 1.8), (1., 4.3, 3.), (.08, .06, .03))
        split = kit.breach(skin, 'split')
        spent = kit.breach(skin, 'spent')
        self.assertLess(len(spent[1]), len(split[1]))
        self.assertLess(len(split[1]), len(skin[1]))
        self.assertLess(spent[2].mean(), skin[2].mean())
        self.assertEqual(sorted(kit.CUE, key=kit.CUE.get), ['glass', 'mirror', 'door', 'split', 'burnt', 'spent'])

    def test_reject_stale_files(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            row = self.parts['body']
            (path/'contact.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Changed contact kit'):
                kit.checked(path)
            (path/'contact.json').write_text(json.dumps(self.data))
            (path/(row['name']+'.json')).write_text(json.dumps(row))
            (path/(row['name']+'.fbx')).write_bytes(b'old')
            with self.assertRaisesRegex(ValueError, 'Changed mesh'):
                kit.checked(path)

    def test_motion_guards(self):
        samples = {}
        glass = {key: dict(bind_m=[1., -2., 2.4]) for key in kit.MOVING[2:]}
        for key in kit.MOVING:
            bind = (glass[key] if key in glass else self.parts[key])['bind_m']
            poses = np.tile([*bind, 1., 0., 0., 0.], (150, 1))
            poses[60:, :3] = [3.1, 0., .12]
            samples[key] = poses
        run = dict(glass=glass, xyz_wxyz=samples, fps=30, frames=150, cues=kit.CUE.copy())
        kit.check_motion(run, self.parts)
        for key, frame, col, value in [('door', 35, 1, 3.), ('door', 90, 4, 8.),
                                       ('chip4', 135, 1, np.nan), ('mirror', 117, 2, -.04),
                                       ('mirror', 149, 2, .52), ('chip1', 145, 0, 2.8)]:
            saved = samples[key][frame, col]
            samples[key][frame, col] = value
            with self.assertRaises(ValueError):
                kit.check_motion(run, self.parts)
            samples[key][frame, col] = saved
        del samples['chip0']
        with self.assertRaisesRegex(ValueError, 'tracks'):
            kit.check_motion(run, self.parts)

    def test_sound_tails(self):
        for shape in ((4,), (4, 2)):
            track = np.ones(shape)
            clip = np.arange(track.size).reshape(shape)+2
            add_clip(track, 3, clip)
            np.testing.assert_array_equal(track[:3], 1)
            np.testing.assert_array_equal(track[3], 1+clip[0])
            for invalid in (-1, len(track), len(track)+1):
                with self.assertRaisesRegex(ValueError, "outside"):
                    add_clip(track, invalid, clip)

    def test_sound_timing(self):
        hits = list(events())
        self.assertEqual([row[2] for row in hits if row[0] == 'reports'], [20, 25, 32])
        self.assertEqual([row[2] for row in hits if row[0] == 'breaks'], [23, 28, 35])
        self.assertEqual([row[2] for row in hits if row[0] in ('mirror', 'door')], [55, 58])
        self.assertEqual(set(kit.LAND), set(kit.MOVING))
        self.assertEqual((min(kit.LAND.values()), max(kit.LAND.values())), (46, 59))
        self.assertEqual((COUNT, RATE), (180, 48000))
        bank = {BEDS['air']: np.zeros(6*RATE)}
        for name, index, *_ in hits:
            bank['802/wav/'+CUTS[name][index]] = np.array([.5])
        near, far = (mix(bank, h) for h in (40, 150))
        self.assertEqual(near.shape, (288000, 2))
        self.assertEqual(near.dtype, np.dtype('<i2'))
        self.assertEqual(near.shape, far.shape)
        self.assertFalse(np.any(near[:32000]))
        self.assertGreater(near[32000, 1], near[32000, 0])
        self.assertGreater(np.abs(near).max(), np.abs(far).max())
        self.assertFalse(np.any(near[-RATE//2:]))
        bank['802/wav/'+CUTS['reports'][0]] = np.full(6*RATE, .5)
        longer = mix(bank, 40)
        self.assertEqual(longer.shape, near.shape)
        self.assertGreater(longer[-RATE//4, 1], 0)
