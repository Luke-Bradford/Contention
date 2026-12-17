"""Tests for the column's frame addressing, flow and self-shadow."""
import json
from pathlib import Path
import unittest

import numpy as np

import column_bake as plume
import column_check as check
from vale_farmsteads import MAP, survey
from vale_intact import centroid
import vale_plan


class RoofSmoke(unittest.TestCase):
    def test_roots_land_inside_all_standing_vale_models(self):
        roots = json.loads(Path(__file__).with_name('column_roots.json').read_bytes())
        layout = vale_plan.build()[-1]['models']
        world = json.loads(MAP.read_bytes())
        plots = {p['id']: p for p in world['features'] if p['type'] == 'building'}
        self.assertEqual(set(plots), set(layout))
        variants = survey()
        used = set()
        shifted = []
        for key, plot in plots.items():
            family = 'church' if key == 'church' else layout[key]['source']
            models = {family: 'Homes' if key in variants else 'UE'}
            if key in variants:
                models[family+'_'+key] = 'Farmsteads'
            p = np.asarray(plot['polygon'])
            cloud = (p.min(0)+p.max(0))//4*2+1
            for model, source in models.items():
                hit = roots[model]
                used.add(model)
                self.assertEqual(hit['source'], source)
                inset = 3.2 if model == 'church' else 2.1
                self.assertAlmostEqual(hit['roof_m']-hit['root_m'], inset)
                self.assertGreater(hit['root_m'], 0.)
                point = cloud+[hit['east_m'], 0]
                np.testing.assert_allclose(point-centroid(p), hit['local_en_m'], atol=.00055)
                self.assertTrue(vale_plan.checks.inside(tuple(point), plot['polygon']), key)
                self.assertEqual(vale_plan.checks.inside(tuple(cloud), plot['polygon']),
                                 not hit['east_m'], key)
                if hit['east_m']:
                    self.assertEqual(hit['east_m'], 2)
                    shifted.append(key)
        self.assertEqual(used, set(roots))
        self.assertEqual(sorted(shifted), ['west_3', 'west_7'])

    def test_crossfade_joins_consecutive_frames(self):
        first, = plume.frames(0, 184)
        last, = plume.frames(63, 184)
        self.assertEqual((last, first), ((120, 1.), (121, 1.)))
        for i in range(64):
            both = list(plume.frames(i, 184))
            self.assertAlmostEqual(sum(weight for _, weight in both), 1.)
            self.assertTrue(all(105 <= frame <= 184 and weight > 0 for frame, weight in both))
        for bad in (-1, 64):
            with self.assertRaises(ValueError):
                list(plume.frames(bad, 184))

    def test_volume_axes_and_all_frame_cells(self):
        a = np.zeros((192, 192, 256, 4), 'u1')
        for i in range(64):
            a[plume.cell(i)] = [i, 0, 0, 0]
        a[19, 7, 3, 1] = 119
        a[13, 17, 255, 2] = 232
        sheet = plume.to_sheet(a)
        self.assertEqual(sheet[7, 3*192+19, 1], 119)
        self.assertEqual(sheet[15*192+17, 15*192+13, 2], 232)
        decoded = check.unpack(sheet)
        np.testing.assert_array_equal(decoded, a)
        for i in range(64):
            self.assertEqual(decoded[48*(i%4), 48*((i//4)%4), 64*(i//16), 0], i)
        with self.assertRaises(ValueError):
            plume.cell(64)

    def test_interpolation_repeats_only_the_turbulence(self):
        a = np.arange(27).reshape(3, 3, 3)
        self.assertAlmostEqual(plume.sample(a, .5, .5, .5), 6.5)
        self.assertEqual(plume.sample(a, -1., 0., 0.), 0)
        self.assertEqual(plume.sample(a, -1., 0., 0., True), 18)
        self.assertEqual(plume.sample(a, 2., 4., 3.), 26)

    def test_ground_and_cap_stay_clear(self):
        d = np.ones((96, 96, 192), 'f')
        a = plume.restrict(d)
        self.assertEqual(a.shape, (48, 48, 64))
        for axis in (0, 1, 2):
            self.assertFalse(np.take(a, [0, -1], axis=axis).any())
        self.assertGreater(a[24, 24, 36], .95)

    def test_wrong_layout_identifies_the_mismatched_field(self):
        record = dict(file='T_RoofSlices.png', sha256='example', frame_xyz=[48, 48, 64],
                      count=64, frames_per_second=12, width_m=18, height_m=32)
        check.check_metadata(record, 'example')
        for name in record:
            changed = dict(record)
            del changed[name]
            with self.assertRaisesRegex(ValueError, name):
                check.check_metadata(changed, 'example')
        with self.assertRaisesRegex(ValueError, 'height_m'):
            check.check_metadata(dict(record, height_m=20), 'example')
        with self.assertRaisesRegex(ValueError, 'smoke field'):
            plume.entrain(np.zeros((48, 48, 63)), 0.)

    def test_light_faces_sun_while_core_is_sheltered(self):
        a = np.zeros((15, 15, 20), 'f')
        a[2:13, 2:13, 2:18] = .64
        packed = plume.pack(a)
        self.assertGreater(packed[12, 7, 9, 1], 190)
        self.assertLess(packed[2, 7, 9, 1], 65)
        self.assertGreater(packed[7, 12, 9, 2], 190)
        self.assertLess(packed[7, 7, 9, 0], packed[7, 7, 17, 0])
        self.assertAlmostEqual((packed[2, 7, 9, 3]/255.)**2, .64)
        self.assertEqual(packed[1, 7, 9, 3], 0)

    def test_entrainment_moves_and_meets_itself(self):
        a = np.zeros(plume.SIZE, 'f')
        a[6:41, 9:39, 2:47] = .5
        start = plume.entrain(a, 0.)
        middle = plume.entrain(a, .25)
        stop = plume.entrain(a, 1.)
        np.testing.assert_allclose(start, stop, atol=1e-6)
        self.assertGreater(np.mean(np.abs(start-middle)), .02)
        for edge in (start, middle):
            self.assertTrue(np.isfinite(edge).all())
            self.assertTrue(np.all((edge >= 0) & (edge <= 1)))
            for axis in (0, 1, 2):
                self.assertFalse(np.take(edge, [0, -1], axis=axis).any())


if __name__ == '__main__':
    unittest.main()
