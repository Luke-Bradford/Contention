"""CPU checks for the #1062 trail strips. No engine, game files or staging pack needed."""
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import unittest

import numpy as np
from PIL import Image, features

import wake_bake as bake
from wake_line import guided_age, line, segment


class WakeAtlas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = [bake.strip(seed) for seed in bake.SEEDS]
        cls.record = json.loads(Path(__file__).with_name('wake_release.json').read_bytes())
        stream = BytesIO()
        Image.fromarray(np.concatenate(cls.frames, axis=1)).save(stream, format='PNG')
        cls.encoded = stream.getvalue()

    def test_packed_layout_and_repeatability(self):
        atlas = np.concatenate(self.frames, axis=1)
        self.assertEqual((512, 512, 4), atlas.shape)
        self.assertEqual(atlas.dtype, np.uint8)
        np.testing.assert_array_equal(atlas[:, :128], bake.strip(bake.SEEDS[0]))
        self.assertEqual(len({x.tobytes() for x in self.frames}), 4)

    def test_release_pixels(self):
        with Image.open(BytesIO(self.encoded)) as png:
            self.assertEqual(png.mode, 'RGBA')
            self.assertEqual(sha256(png.tobytes()).hexdigest(), self.record['rgba_sha256'])

    def test_release_png(self):
        # PNG encoders may deflate identical pixels differently.
        if features.version('zlib') != self.record['png_zlib']:
            self.skipTest(f"PNG file hash requires zlib {self.record['png_zlib']}")
        self.assertEqual(sha256(self.encoded).hexdigest(), self.record['sha256']['T_Wake.png'])

    def test_coverage_disappears_before_sides_and_ends(self):
        for tile in self.frames:
            for field in tile.transpose(2, 0, 1)[1:]:
                self.assertFalse(field[:, :6].any() or field[:, -6:].any())
                self.assertFalse(field[:23].any() or field[-23:].any())

    def test_fresh_lengthwise_filaments_thin_and_fray(self):
        for tile in self.frames:
            light, loose, thin, fresh = tile.astype(float).transpose(2, 0, 1)/255.
            self.assertTrue(.09 < thin.mean() < loose.mean() < fresh.mean() < .22)
            self.assertLess(np.average(light, weights=fresh), light.mean())
            cross, along = (np.abs(np.diff(fresh, axis=i)).mean() for i in (1, 0))
            self.assertGreater(cross, 2.*along)
            centre = fresh[164:348].mean(axis=1)
            late = thin[164:348].mean(axis=1)
            self.assertGreater(centre.min(), .15)
            self.assertGreater(late.std()/late.mean(), centre.std()/centre.mean())

    def test_dispersed_field_keeps_detail_across_its_width(self):
        for tile in self.frames:
            thin = tile[:, :, 2].astype(float)
            cross, along = (np.abs(np.diff(thin, axis=i)).mean() for i in (1, 0))
            # Correlating all the filaments in a row produced transverse bands.
            self.assertGreater(cross, 1.4*along)

    def test_soft_overlap_at_minimum_stretch(self):
        # Test all 16 possible joins at the minimum 2.4 times centre spacing.
        profiles = [t[:, :, 3].mean(axis=1)/255. for t in self.frames]
        v = (np.arange(512)+.5)/512
        x = np.linspace(.0, 1., 151)/2.4
        for a in profiles:
            for b in profiles:
                mass = np.interp(.5+x, v, a)+np.interp(.5+x-1./2.4, v, b)
                self.assertGreater(mass.min(), .18)


class WakeLine(unittest.TestCase):
    def test_wind_and_lifetime(self):
        for seed in range(12):
            self.assertIsNone(segment(-.1, 1.5, seed, 0., True))
            self.assertIsNone(segment(12., 1.5, seed, 0., True))
            left = segment(3., 1.5, seed, -2., True)
            right = segment(3., 1.5, seed, 2., True)
            self.assertEqual(left[1:], right[1:])
            self.assertLess(left[0][1], -3.8)
            self.assertGreater(right[0][1], 3.8)

    def test_motor_fade_preserves_geometry_and_event_count(self):
        def at(age, wake):
            return list(line((0., 43., 40.), math.radians(42.), age, wake))
        self.assertEqual(len(at(-.3, True)), 0)
        self.assertEqual(len(at(0., True)), 32)
        self.assertEqual(len(at(.3, True)), 64)
        self.assertEqual(len(at(13., True)), 0)
        for old, new in zip(at(0., False), at(0., True), strict=True):
            self.assertEqual(old[:4], new[:4])
            self.assertEqual(old[4][:3], new[4][:3])
            self.assertEqual(old[4][4]*2.+old[4][5]*4., new[4][4])
        self.assertEqual(at(0., True)[-1][4][3], 0.)
        self.assertGreater(at(0., True)[-2][4][3], at(0., False)[-2][4][3])

    def test_guided_release_never_precedes_crossing(self):
        for hz in (30, 60, 120):
            self.assertLess(guided_age(.49, .5, 1., hz, True), 0.)
            # Born after the previous draw. Now stamping leaves it invisible this frame.
            self.assertEqual(guided_age(.506, .5, 1., hz, False), 0.)
            self.assertAlmostEqual(guided_age(.506, .5, 1., hz, True), .006)
            for now in (.565, .576, .889):
                stamped = guided_age(now, .5, 1., hz, False)
                interpolated = guided_age(now, .5, 1., hz, True)
                self.assertAlmostEqual(interpolated, now-.5)
                self.assertLessEqual(abs(interpolated-stamped), 1./hz)

    def test_guided_exact_update_and_neighbours(self):
        for rate in (30, 60, 120):
            for frame in (1, 2, 3):
                boundary = .5+frame/rate
                for now, count in ((math.nextafter(boundary, 0.), frame-1), (boundary, frame),
                                   (math.nextafter(boundary, 1.), frame)):
                    self.assertAlmostEqual(guided_age(now, .5, 1., rate, False), count/rate)
                    self.assertAlmostEqual(guided_age(now, .5, 1., rate, True), now-.5)

    def test_alpha_compensates_for_distant_overlap(self):
        def first(y):
            return next(line((0., y, 1.), 0., 2., True))
        near = first(40.)
        far = first(200.)
        self.assertGreater(far[1], near[1])
        self.assertAlmostEqual(near[1]*near[4][3], far[1]*far[4][3])
        self.assertEqual(near[4][4:], far[4][4:])
