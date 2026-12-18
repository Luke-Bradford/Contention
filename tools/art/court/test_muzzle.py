"""Tank blast regression tests without UE, Blender, or private assets."""
from math import nan, hypot
import unittest

import numpy as np

import muzzle as gun
import muzzle_bake as bake
from muzzle_check import unpack


class TankBlast(unittest.TestCase):
    def test_timing_and_flash_overlap(self):
        for kind, seconds in gun.DURATION.items():
            for i in range(64):
                self.assertAlmostEqual(gun.frame(kind, bake.age(i, kind == 'Lift')), i)
            self.assertEqual(gun.frame(kind, seconds), 63.)
            for t in (nan, -.1, seconds+.001):
                with self.assertRaises(ValueError):
                    gun.frame(kind, t)
        self.assertGreater(gun.frame('Lift', .08), 9)
        self.assertLess(gun.frame('Jet', .08), 4)

    def test_ground_payload_round_trip_including_negative_slopes(self):
        offsets = tuple(x*.073-y*.041 for x, y in gun.SAMPLES)
        packed, lo, hi = gun.terrain(offsets)
        decoded = []
        for v in np.asarray(packed[:4], 'f'):
            decoded.extend((int(v) % 1024, int(v)//1024))
        decoded.append(packed[4])
        restored = (np.array(decoded)-512)*.02
        np.testing.assert_allclose(restored, offsets, atol=.010001)
        self.assertEqual((lo, hi), (restored.min(), restored.max()))
        for v in ((0.,)*8, (0.,)*10, (100.,)*9, (nan,)*9):
            with self.assertRaises(ValueError):
                gun.terrain(v)

    def test_profile_coordinates_and_tile_slots(self):
        vals = np.linspace(-1.5, 2., 1024)
        for slot in (0, 7, 32, 63):
            bed, pixels = gun.profile(vals, slot)
            self.assertEqual(len(pixels), 1024)
            lo, hi, selected = bed
            self.assertEqual(slot, selected)
            restored = lo+np.frombuffer(pixels, 'u1').astype(float)*(hi-lo)/255
            np.testing.assert_allclose(restored, vals, atol=.007)
            c, size, data = gun.pose('Lift', .75, 'earth', 31, bed=bed)
            self.assertAlmostEqual(size[2], 5.75)
            self.assertAlmostEqual(c[2]-size[2]/2, -1.5-bake.DX)
            self.assertEqual(data[-5:], (-1.5, 2., 0., 0., -1.-slot))
        for n, slot in ((1, 0), (1024, -1), (1024, 64), (1024, 1.25)):
            with self.assertRaises(ValueError):
                gun.profile(vals[:n], slot)
        with self.assertRaises(ValueError):
            gun.pose('Jet', .15, 'earth', 4, bed=bed)
        with self.assertRaises(ValueError):
            gun.pose('Lift', .15, 'earth', 4, (0.,)*9, bed=bed)

    def test_shot_bounds_and_instance_layout(self):
        grade = tuple(x*.08 for x, y in gun.SAMPLES)
        c, size, data = gun.pose('Lift', .25, 'track', 3, grade)
        self.assertEqual(len(data), 17)
        self.assertEqual(len(data), len(gun.COMMON)+len(gun.HEIGHTS))
        self.assertAlmostEqual(c[0]-size[0]/2, -9.)
        self.assertAlmostEqual(c[2]-size[2]/2, min(grade)-bake.DX)
        self.assertAlmostEqual(c[2]+size[2]/2, max(grade)+2.25-bake.DX)
        c, size, data = gun.pose('Jet', .25, 'track', 3)
        self.assertEqual((c, size), ((4.5, 0., .75), (12., 6., 6.)))
        self.assertEqual(len(data), 12)
        for kind, shape in [('Lift', bake.DUST), ('Jet', bake.GAS)]:
            self.assertEqual(gun.SPAN[kind], tuple(n*bake.DX for n in shape))

    def test_burst_colour_and_seed_never_change_ground_or_gas_source(self):
        grade = tuple(x*.04-y*.015 for x, y in gun.SAMPLES)
        cases = {key: gun.pose('Lift', .55, key, 2, grade) for key in gun.PIGMENT}
        earth = cases['earth']
        self.assertEqual(cases['water'][2][1], 0.)
        self.assertLess(cases['wet_mud'][2][1], cases['dry_grass'][2][1])
        self.assertGreater(earth[2][6], earth[2][8])
        self.assertGreater(cases['snow'][2][8], cases['snow'][2][6])
        other = gun.pose('Lift', .55, 'earth', 105, grade, (14., -25.))
        self.assertEqual(other[:2], earth[:2])
        self.assertEqual(other[2][12:], earth[2][12:])
        self.assertNotEqual(other[2][2:4], earth[2][2:4])
        self.assertEqual(other[2][4:6], (1., -1.))
        self.assertEqual(gun.pose('Jet', .55, 'water', 2), gun.pose('Jet', .55, 'earth', 2))

    def test_barrel_pitch_about_trunnion_with_baked_slew(self):
        for unit in ('adc_mbt', 'edp_mbt'):
            for state in (True, False):
                p, a = gun.barrel(unit, state, 0.)
                q, b = gun.barrel(unit, state, 10.)
                self.assertEqual(p, q)
                self.assertEqual(a[1], b[1])
                self.assertGreater(b[2], a[2])
                self.assertAlmostEqual(hypot(*(x-y for x, y in zip(a, p))), 4.39, places=5)
                self.assertAlmostEqual(hypot(*(x-y for x, y in zip(b, p))), 4.39, places=5)
        with self.assertRaises(ValueError):
            gun.barrel('missing', True, 0.)

    def test_bad_payload_is_rejected(self):
        for kind, pigment, seed in [('Puff', 'snow', 1), ('Lift', 'bogus', 2), ('Lift', 'hard', 1.5)]:
            with self.assertRaises(ValueError):
                gun.pose(kind, .5, pigment, seed, (0.,)*9)
        for bed in [(0., 1., True), (0., 1., 64), (0., 1., 1.5), (1., 1., 4), (nan, 1., 4)]:
            with self.assertRaises(ValueError):
                gun.pose('Lift', .15, 'earth', 4, bed=bed)
        with self.assertRaises(ValueError):
            gun.pose('Lift', .15, 'earth', 4, (0.,)*9, wind=(nan, 0.))
        with self.assertRaises(ValueError):
            gun.barrel('adc_mbt', 'intact', 0.)

    def test_atlas_xyz_survives_unpack(self):
        shape = (6, 4, 2)
        data = np.empty((24, 16, 8, 4), 'u1')
        for i in range(64):
            data[bake.block(i, shape)] = i
        data[5, 3, 4, 1] = 91
        sheet = bake.atlas(data)
        self.assertEqual(sheet[3, 4*24+5, 1], 91)
        self.assertEqual(sheet[-1, -1, 0], 63)
        np.testing.assert_array_equal(unpack(sheet, shape), data)
        with self.assertRaises(ValueError):
            bake.block(64, shape)

    def test_ground_ring_reaches_full_width_then_disperses(self):
        def field(t):
            rng = np.random.default_rng(1081)
            d = bake.dust_frame(t, rng.standard_normal((48, 48, 48), dtype='f'))
            return (bake.encode(d)[..., 3].astype('f')/255)**2

        self.assertFalse(field(0.).any())
        self.assertFalse(field(3.25).any())
        a, b, c = field(.11), field(.51), field(2.3)
        self.assertGreater(b.sum(), 3*a.sum())
        self.assertLess(c.sum(), .65*b.sum())
        self.assertGreater(b[48:].sum(), 2*b[:48].sum())
        self.assertGreater(b[:, :, :7].sum(), .94*b.sum())
        self.assertLess(b[45:51, 61:67].mean(), .42*b.mean())
        for axis in range(3):
            self.assertFalse(np.take(b, (0, -1), axis=axis).any())

    def test_atlas_encoding_saturates_and_rejects_invalid_input(self):
        d = np.zeros(bake.GAS, 'f')
        d[15, 15, 12] = 1.5
        self.assertEqual(bake.encode(d)[15, 15, 12, 3], 255)
        self.assertFalse(bake.gas_frame(d, 0.).any())
        self.assertFalse(bake.gas_frame(d, 1.575).any())
        d[10, 10, 10] = nan
        with self.assertRaises(ValueError):
            bake.encode(d)
        with self.assertRaises(ValueError):
            bake.gas_frame(d, .3)
