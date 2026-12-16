"""Portable checks for the wet road, interior loop and camera plates."""
import json
from pathlib import Path
import unittest

import numpy as np

from bodywork_rules import HIT
import cab_smoke
from cab_effects import LAMPS, SPAN, stain, to_local
from cab_fire import FINISH, FRAMES, FPS, IGNITE, REACH_ROAD, RECT, ROAD, START, inflows, lights
from cab_loop import COUNT, FIRST, LO, PIVOT, SHAPE, SPAN as WIDTH, blend, project, sources
from combat_atlas import N


class CabFire(unittest.TestCase):
    def test_delayed_light(self):
        self.assertEqual(START, HIT['door'])
        self.assertLess(START, IGNITE)
        self.assertLess(IGNITE, REACH_ROAD)
        flows = list(inflows())
        self.assertEqual(min(f[2] for f in flows if f[4]), IGNITE)
        self.assertEqual(min(f[2] for f in flows if f[0][2] < 1), REACH_ROAD)
        self.assertTrue(all(START < a <= b <= FINISH for _, _, a, b, _, _ in flows))
        self.assertTrue(all(lights(f) == (0., 0., 0.) for f in range(1, START+1)))
        self.assertTrue(all(lights(f)[2] == 0 for f in range(1, REACH_ROAD+1)))
        self.assertGreater(min(lights(FINISH)), 0)
        self.assertEqual(FINISH, 9*FPS)

    def test_camera_plate(self):
        self.assertEqual(set(RECT), {40, 150})
        for x, y, w, h in RECT.values():
            self.assertTrue(0 < x < 960 < x+w < 1920)
            self.assertTrue(0 < y < 540 < y+h < 1080)
            self.assertTrue(all(i % 2 == 0 for i in (x, y, w, h)))

    def test_stain(self):
        a = stain()
        self.assertEqual(a.shape, (512, 512, 4))
        self.assertEqual(a.dtype, np.uint8)
        self.assertFalse(a[[0, -1]].any() or a[:, [0, -1]].any())
        self.assertTrue(np.array_equal(a[..., 3], a[..., :3].max(axis=2)))
        self.assertGreater(a[..., 0].sum(), 1000)
        self.assertGreater(a[..., 1].sum(), a[..., 0].sum())
        self.assertFalse(np.array_equal(a[..., 2], a[..., 0]))

    def test_kit_alignment(self):
        def record(stem):
            return json.loads(Path(__file__).with_name(stem+'.json').read_bytes())
        kit, loop, body = map(record, ('cab_fire', 'cab_loop', 'bodywork'))
        for asset in (kit, loop):
            self.assertEqual(asset['unit'], body['unit'])
            self.assertEqual(asset['body_sha256'], body['parts']['crushed']['sha256'])
            self.assertEqual(asset['front'], '-Y')
            self.assertIs(asset['presentation_only'], True)
        self.assertEqual(kit['lights_m'], dict(zip(('inside', 'opening', 'road'), map(to_local, LAMPS), strict=True)))
        self.assertEqual(kit['study_frames'], dict(ignition=IGNITE, road_glow=REACH_ROAD, last=FINISH))
        self.assertEqual(kit['decal']['centre_m'], to_local((*ROAD[:2], 0.)))
        self.assertEqual(kit['decal']['size_m'], SPAN)
        self.assertEqual(loop['pivot_m'], to_local(PIVOT))
        self.assertEqual(loop['span_m'], WIDTH)
        self.assertEqual(loop['duration_s'], COUNT/FPS)
        self.assertEqual(loop['pivot_uv'], [.5, 246/N])
        self.assertEqual(loop['grid'], [8, 8])
        self.assertEqual(loop['frames'], COUNT)
        self.assertEqual(loop['tile_px'], N)
        self.assertEqual(loop['alpha'], 'straight')
        self.assertRegex(loop['sha256'], '^[0-9a-f]{64}$')
        self.assertRegex(kit['decal']['sha256'], '^[0-9a-f]{64}$')

    def test_smoke(self):
        record = json.loads(Path(__file__).with_name('cab_smoke.json').read_bytes())
        kit = json.loads(Path(__file__).with_name('cab_fire.json').read_bytes())
        self.assertEqual(set(record['sha256']), {record['texture'], *record['data_linear']})
        self.assertEqual(record['body_sha256'], kit['body_sha256'])
        self.assertEqual(record['pivot_m'], to_local(cab_smoke.BASE))
        self.assertEqual(record['duration_s'], COUNT/FPS)
        self.assertEqual(record['span_m'], cab_smoke.SPAN)
        self.assertEqual(len(record['data_linear']), 2)
        shape = tuple(round(s/cab_smoke.TAIL_STEP) for s in cab_smoke.TAIL_SIZE)
        grid = np.zeros(shape, 'f')
        grid[65:80, 24:41, 6:29] = .47
        rgb, rlt, bbf = cab_smoke.shade(grid, cab_smoke.FIRST)
        self.assertTrue(np.isfinite(rgb).all())
        self.assertGreater(rgb[..., 3].sum(), 50.)
        self.assertFalse(np.array_equal(rlt[..., :3], bbf[..., :3]))
        for layer in (rlt, bbf):
            self.assertTrue(np.array_equal(layer[..., 3], rgb[..., 3]))
            self.assertTrue(layer.min() >= 0 and layer.max() <= 1.)
        for a in (rgb[..., 3], rgb[..., 3].T):
            self.assertFalse(a[:6].any() or a[-6:].any())

    def test_wrap(self):
        for i in range(COUNT):
            self.assertAlmostEqual(sum(w for _, w in sources(i)), 1.)
            self.assertTrue(all(0 < k <= FRAMES and w > 0 for k, w in sources(i)))
        self.assertEqual(list(sources(0)), [(FIRST, 1.)])
        k, w = list(sources(COUNT-1))[-1]
        self.assertEqual(k+1, FIRST)
        self.assertGreater(w, .99)
        with self.assertRaises(ValueError):
            list(sources(COUNT))

    def test_project_and_occlude(self):
        self.assertGreater(LO[2], 0)
        fire = np.zeros(SHAPE, 'f')
        dense = np.zeros_like(fire)
        fire[24:30, 15:19, 7:18] = .95
        clear = project(fire, dense, FIRST)
        dense[:, :15] = .8
        fog = project(fire, dense, FIRST)
        self.assertGreater(clear[..., 3].sum(), fog[..., 3].sum())
        self.assertGreater(fog[..., 3].sum(), 1.)
        edge = project(np.ones_like(fire), dense, FIRST)[..., 3]
        for array in (edge, edge.T):
            self.assertFalse(array[:6].any() or array[-6:].any())
        empty = np.zeros_like(clear)
        empty[..., 2] = 1.
        pair = blend([(clear, .5), (empty, .5)])
        single = blend([(clear, 1.)])
        opaque = pair[..., 3] > 4
        self.assertTrue(opaque.any())
        self.assertTrue(np.array_equal(pair[opaque, :3], single[opaque, :3]))
        self.assertLessEqual(np.abs(2*pair[..., 3].astype(int)-single[..., 3]).max(), 1)
