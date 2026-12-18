"""Tank blast regression checks with no engine packages or private source files."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import front_bake as front
from front_check import profile
from front_mask import barrel_pixels
from muzzle_bake import DX, DUST, SECONDS, age, dust_frame, encode, grid


class Blast(unittest.TestCase):
    def test_rising_front_stays_torn_and_low(self):
        noise = front.field()
        for i in (16, 20, 25, 32, 39, 48):
            with self.subTest(frame=i):
                t = age(i, True)
                old = profile(encode(dust_frame(t, noise)))
                frame = encode(front.dust(t, noise))
                head, side, variation, area, peak = profile(frame)
                self.assertGreater(head, side+.24)
                self.assertGreater(head, old[0]+.22)
                self.assertLess(side, .4)
                self.assertTrue(.88 < area/old[3] < 1.12)
                self.assertLess(peak, .90)
                if i >= 25:
                    self.assertGreater(variation, old[2]+.12)
                d = (frame[..., 3].astype(float)/255.)**2
                self.assertGreater(d[:, :, :7].sum(), .88*d.sum())
                self.assertGreater(d[:, :, 1].sum(), 0.)
                for axis in range(3):
                    self.assertFalse(np.take(d, [0, -1], axis=axis).any())

    def test_start_sweep_settle_and_reset(self):
        noise = front.field()
        for t in (0., .012, SECONDS[0]):
            self.assertFalse(front.dust(t, noise).any())
        for t in (-.01, SECONDS[0]+.01, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                front.dust(t, noise)
        x, y, _ = grid(DUST)
        radius = np.hypot(x-9., y-12.)
        sweep, areas = [], []
        for i in (9, 16, 25, 32, 48, 59):
            a = encode(front.dust(age(i, True), noise))[..., 3]
            w = 1.-np.exp(-2.4*DX*((a.astype(float)/255.)**2).sum(axis=2, keepdims=True))
            sweep.append((w*radius).sum()/w.sum())
            areas.append(w.sum())
            if i == 25:
                rim = w[(radius > 4.) & (radius < 7.)].mean()
                self.assertLess(w[radius < 1.].mean(), .10*rim)
        self.assertTrue(sweep[0] < sweep[1] < sweep[2] < sweep[3])
        self.assertTrue(0 < areas[0] < areas[1] < areas[2] < areas[3] > areas[4] > areas[5] > 0)

    def test_profile_rejects_bad_shape_type_and_empty_sectors(self):
        for frame in (np.zeros(DUST, 'u1'), np.zeros(DUST+(4,), 'f'), np.zeros(DUST+(4,), 'u1')):
            with self.assertRaises(ValueError):
                profile(frame)

    def test_depth_mask_keeps_only_the_barrel_end(self):
        near = [5000.]*24
        far = near.copy()
        for i in (*range(2, 8), 14, 15, 19):
            far[i] += 200.
        far[10] += 32.
        self.assertEqual(barrel_pixels(near, far, 12), [6, 7, 19])
        for w in (0, -1, 13):
            with self.assertRaises(ValueError):
                barrel_pixels(near, far, w)
        for a, b in (([], []), (near, far[:-1]), (near, near),
                     ([float('inf')]+near[1:], far), (near, far[:-1]+[float('nan')])):
            with self.assertRaises(ValueError):
                barrel_pixels(a, b, 12)
        for indices in ((0, 4), (4, 11), (4, 16)):
            clipped = near.copy()
            for i in indices:
                clipped[i] += 200.
            with self.assertRaises(ValueError):
                barrel_pixels(near, clipped, 12)

    def test_delivery_preserves_jet_and_ground(self):
        old = json.loads(front.ORIGINAL.read_bytes())['sha256']
        release = json.loads(front.ORIGINAL.with_name('front_release.json').read_bytes())
        self.assertEqual(release['path'], 'Saved/Court/Front1081')
        pins = release['sha256']
        self.assertEqual(set(pins), {'bore.json', 'T_Lift.png', 'T_Jet.png', 'T_Bed.png'})
        for name, pin in pins.items():
            self.assertRegex(pin, r'^[0-9a-f]{64}\Z')
            self.assertEqual(pin == old[name], name in ('T_Jet.png', 'T_Bed.png'))

    def test_input_checks_each_source_before_baking(self):
        files = {name: name.encode() for name in ('bore.json', 'T_Jet.png', 'T_Bed.png')}
        pins = {name: sha256(data).hexdigest() for name, data in files.items()}
        manifest = json.dumps({'sha256': pins}).encode()

        def read(path):
            return manifest if path == front.ORIGINAL else files[path.name]

        with patch.object(Path, 'read_bytes', read):
            self.assertEqual(front.inputs(Path('source')), files)
            for name in files:
                with self.subTest(name=name), patch.dict(files, {name: b'changed'}):
                    with self.assertRaisesRegex(ValueError, 'Changed Bore source'):
                        front.inputs(Path('source'))
