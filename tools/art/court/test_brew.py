"""Test the one-shot controls, clamped edges and Unreal slice packing without a GPU."""
import math
import unittest

import numpy as np

from brew import DIMS, END, FRAMES, NAME, SIDE, SLOTS, TILES, event
from brew_gas import LAST
from brew_volume import atlas, shade
import hull_fire


class Ignition(unittest.TestCase):
    def test_replay(self):
        self.assertEqual(SLOTS[NAME][:11], hull_fire.SLOTS[hull_fire.NAME])
        self.assertEqual(LAST, FRAMES)
        for phase in (0., .19, .72, 1.):
            samples = [event(i*END/100, phase, brewed=True) for i in range(100)]
            self.assertEqual(samples[0][0], 0.)
            self.assertEqual(samples[31], event(31*END/100, phase, brewed=True))
            self.assertTrue(all(a[0] < b[0] < FRAMES-1 for a, b in zip(samples, samples[1:])))
            self.assertTrue(all(abs(s[2]) <= 1 and s[2] != 0 for s in samples))
            self.assertEqual(len({s[1:] for s in samples}), 1)
            for t in (END, END+3, 600.):
                self.assertEqual(event(t, phase, brewed=True), (0.,)*3)
            self.assertEqual(event(.05, phase, brewed=False), (0.,)*3)
        self.assertLess(event(.2, .1, brewed=True)[2], 0.)
        self.assertGreater(event(.2, .6, brewed=True)[2], 0.)

    def test_layout_mismatch(self):
        from brew import instance
        prefix = tuple(range(11))
        self.assertEqual(instance(prefix, .2, .3, brewed=True), prefix+event(.2, .3, brewed=True))
        for values in (prefix[:-1], prefix+(0,)):
            with self.assertRaises(ValueError):
                instance(values, .2, .3, brewed=True)

    def test_stage_guard(self):
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from brew import private_stage
        with TemporaryDirectory() as work:
            game = Path(work)
            root = game/'Saved'/'Court'/'Demo'
            stage = root/'Stage1'
            (stage/'Content').mkdir(parents=True)
            (stage/'Reload.uproject').touch()
            (game/'Contention.uproject').touch()
            private_stage(root, stage)
            with self.assertRaises(ValueError):
                private_stage(root, game)
            os.link(game/'Contention.uproject', stage/'Content'/'copy')
            with self.assertRaisesRegex(ValueError, "Linked content"):
                private_stage(root, stage)

    def test_partial_clip(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import brew_encode

        def fail(root, folder, height, ff, result):
            result.write_bytes(b'partial')
            raise RuntimeError('interrupted')

        with TemporaryDirectory() as work:
            folder = Path(work)
            path = folder/'frame-10.png'
            path.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'frame-10.png'):
                brew_encode.frame_bytes(path)
            with patch.object(brew_encode, 'render', fail):
                with self.assertRaises(RuntimeError):
                    brew_encode.encode(folder, folder, '18', None)
            self.assertEqual(list(folder.iterdir()), [path])

    def test_invalid(self):
        for t, phase, brewed in ((-1., 0., True), (0., math.nan, True), (2., 1.2, False),
                                 (math.inf, .2, True), (.4, 0., 'false')):
            with self.assertRaises(ValueError):
                event(t, phase, brewed=brewed)

    def test_cooling(self):
        full = np.ones((SIDE,)*3, dtype='f')
        hot = shade(full, full*3, full, 10)
        soot = shade(full, full*3, full, 36)
        self.assertGreater(hot[..., 0].sum(), 0)
        self.assertGreater(soot[..., 3].sum(), 0)
        self.assertFalse(soot[..., :2].any())
        for axis in range(3):
            self.assertFalse(hot.take([0, -1], axis=axis).any())
        self.assertFalse(shade(full, full*3, full, FRAMES-1).any())

    def test_audio(self):
        from brew_sound import BEDS, MOTOR, WEIGHT, DEBRIS, N, RATE, mix
        silence = np.zeros(N)
        sounds = {name: silence for name in
                  [MOTOR, BEDS['air'], DEBRIS, WEIGHT, '802/wav/impact_metal/metal_a_2',
                   '802/wav/impact_metal/metal_a_0', '802/wav/impact_metal/metal_b_2',
                   '802/wav/blast_small/mid/single/small_0', '802/wav/hit_pen/pen_1']}
        for name in set(sounds)-{MOTOR, BEDS['air']}:
            sounds[name] = np.array([.1, .4, .2])
        for h in (18, 40, 150):
            a = mix(sounds, h, 98)
            self.assertEqual(a.shape, (N, 2))
            self.assertEqual(a.dtype, np.dtype('<i2'))
            self.assertFalse(a[:25*RATE//30-4].any())
            self.assertGreater(a[25*RATE//30:25*RATE//30+3].max(), 1000)
        with self.assertRaises(ValueError):
            mix(sounds, 150, -1)

    def test_track_contact(self):
        import brew_track as track

        for x in (-3., -1., 0., 1., 3.):
            for side in (-1, 1):
                y = track.wheel(x, side)
                bottom, normal = track.profile(x, y)
                self.assertLess(abs(bottom), .04)
                self.assertLess(bottom, track.bed(x, y + .56*side))
                self.assertAlmostEqual(math.hypot(*normal), 1.)
                self.assertGreater(normal[2], .85)
        wet, dry = [], []
        for x in range(-42,43):
            c,w = track.cover(x, track.wheel(x, 1))
            if abs(x) <= 3 or w > .95:
                self.assertGreaterEqual(c, .9)
            if not w:
                dry.append(c)
            self.assertEqual(track.cover(x, track.axis(x)+4.), (0.,0.))
            wet.append(w)
        self.assertGreater(max(wet)-min(wet), .9)
        self.assertGreater(max(dry)-min(dry), .5)
        points, normals, indices = track.surface()
        self.assertEqual(len(points), len(normals))
        tris = np.array(points)[np.array(indices).reshape(-1,3)]
        upward = np.cross(tris[:,2]-tris[:,0], tris[:,1]-tris[:,0])
        self.assertTrue((upward[:,2]>0.).all())

    def test_settling(self):
        from brew_fragments import pieces
        from brew_track import bed

        fragments = pieces(907)
        self.assertEqual(fragments, pieces(907))
        self.assertGreaterEqual(len(fragments), 60)
        self.assertLessEqual(len(fragments), 98)
        self.assertNotEqual(fragments, pieces(916))
        for part in fragments:
            x,y,z = part.position(part.landing)
            self.assertAlmostEqual(z, bed(x,y)+.017, places=4)
            self.assertGreater(abs(y+.28*x),2.6)
            x,y,z = part.position(part.landing+.115)
            self.assertGreater(z, bed(x,y)+.095)
            self.assertTrue(np.allclose(part.position(5.), part.position(10.),atol=1.e-5))
            for n in range(100):
                x,y,z = part.position(n*.0333)
                self.assertGreaterEqual(z, bed(x,y))

    def test_rotating_turret(self):
        from brew_fragments import throw, FLIGHT
        for moment in (.01, .36, .91, 1.75, 2.20):
            first, mid, last = [np.array(throw(t)[0]) for t in (moment-.01, moment, moment+.01)]
            np.testing.assert_allclose((first+last-2*mid)/.01**2, (0., 0., -9.8), atol=1.e-7)
        p0, r0 = throw(0.)
        self.assertAlmostEqual(p0[2], 2.38950453)
        self.assertEqual(r0, (94., 0., 0.))
        self.assertAlmostEqual(throw(FLIGHT)[0][2], .738)
        self.assertGreater(throw(FLIGHT+.11)[0][2], .738)
        self.assertEqual(throw(3.), throw(10.))
        with self.assertRaises(ValueError):
            throw(-1.)

    def test_fitted_geometry(self):
        from brew_fittings import hull, turret
        for kit in (turret(), hull()):
            p = np.asarray(kit.p)
            self.assertTrue(np.isfinite(p).all())
            self.assertLess(len(kit.tri)//3, 6500)
            self.assertEqual(len(p), len(kit.normals))
            self.assertEqual(len(p), len(kit.rgb))
            self.assertTrue(np.all((0. <= np.asarray(kit.rgb)) & (np.asarray(kit.rgb) <= 1.)))
            a,b,c = p[np.asarray(kit.tri).reshape(-1,3)].transpose(1,0,2)
            self.assertTrue(np.all(np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-7))

    def test_bank_and_verge(self):
        import brew_field
        from brew_track import axis
        cover = list(brew_field.grass())
        self.assertEqual(cover, list(brew_field.grass()))
        for _,x,y,scale,_ in cover:
            self.assertGreater(scale, 0.)
            self.assertFalse(.67 < abs(y-axis(x)) < 1.98)
        trees = [(x,y) for name,x,y,_,_ in brew_field.woody() if name.startswith('tree_')]
        self.assertTrue(trees)
        self.assertTrue(all(abs(y-axis(x))>3. for x,y in trees))

    def test_layout(self):
        x, y, z = DIMS[NAME]
        field = np.zeros((SIDE, SIDE, SIDE, 4), 'u1')

        def frames():
            for i in range(FRAMES):
                field[7, 9, 4, 3] = i+1 if i < FRAMES-1 else 0
                yield field

        sheet = atlas(frames())
        self.assertEqual(sheet.shape, (y*z//TILES, x*TILES, 4))
        for i in range(FRAMES):
            layer = (i//16)*SIDE+7
            row = (layer//TILES)*y+((i//4)%4)*SIDE+9
            col = (layer%TILES)*x+(i%4)*SIDE+4
            self.assertEqual(sheet[row, col, 3], i+1 if i < FRAMES-1 else 0)
        with self.assertRaises(ValueError):
            atlas([])
        with self.assertRaises(ValueError):
            atlas([field])
