"""Asset-free tests of the shell plume from density to packed game frames."""
import ast
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import billow
import billow_kit as kit
from billow_tracer import STEP, carry, source, trilinear


class ShellSmoke(unittest.TestCase):
    def test_interpolation_in_cache_space(self):
        x, y, z = np.indices((5, 6, 7), dtype='f')
        points = np.array([[1.75, 2., 4.5], [.5, 3.25, 3.25]], 'f')
        np.testing.assert_allclose(trilinear(2*x+3*y-z, points), points @ [2., 3., -1.])

    def test_carry_with_changing_cache_bounds(self):
        density = np.zeros((16, 12, 10), 'f')
        density[1:-1, 1:-1, 1:-1] = .2
        velocity = np.zeros((*density.shape, 3), 'f')
        inlet = source(64)
        first, old = carry(density, (9, 6, 30), velocity, inlet, None, 1)
        self.assertGreater(first.max(), 1.5*density.max())
        np.testing.assert_array_equal(first, carry(density, (9, 6, 30), velocity, source(64), None, 1)[0])
        velocity[..., 0] = 1./STEP
        moved, _ = carry(density, (10, 6, 30), velocity, inlet, old, 2)
        still, _ = carry(density, (10, 6, 30), 0.*velocity, inlet, old, 2)
        self.assertLess(np.abs(first-moved).sum(), .3*np.abs(first-still).sum())
        for m in (first, moved, still):
            np.testing.assert_array_equal(m > 0, density > 0)
            self.assertAlmostEqual(float(m.sum()/density.sum()), 1., places=5)
        with self.assertRaises(ValueError):
            carry(density, (0, 0, 0), velocity[..., 0], inlet, None, 1)
        with self.assertRaises(ValueError):
            carry(0.*density, (0, 0, 0), velocity, inlet, None, 1)

    def test_scatter_light_from_all_six_directions(self):
        # Dense isolated cube. Compare each exposed edge to its own far side.
        gas = np.zeros((28, 20, 28), 'f')
        gas[2:-2, 2:-2, 2:-2] = .9
        light = billow.directions(gas, (98, 50, 69), 25.)
        rgb, rlt, bbf = billow.encode(light)
        for layer in (rlt, bbf):
            np.testing.assert_array_equal(rgb[..., 3], layer[..., 3])
        a = rgb[..., 3].astype(float)
        self.assertGreater(a.max(), 180)
        x = int(np.rint(np.sum(a*billow.X)/a.sum()))
        y = int(np.rint(np.sum(a*billow.Y)/a.sum()))
        self.assertAlmostEqual(x, 127.5, delta=.6)
        self.assertAlmostEqual(y, 246.-.5-83.*256/(224*billow.SPAN), delta=1.)
        self.assertGreater(rlt[y, x+13, 0], rlt[y, x+13, 1])
        self.assertLess(rlt[y, x-13, 0], rlt[y, x-13, 1])
        self.assertGreater(rlt[y-13, x, 2], bbf[y-13, x, 0])
        self.assertLess(rlt[y+13, x, 2], bbf[y+13, x, 0])
        self.assertGreater(bbf[y, x, 2], bbf[y, x, 1])
        self.assertGreater(rgb[y-13, x, 0], rgb[y+13, x, 0])

    def test_straight_colour_and_soft_guard(self):
        pixels = np.ones((256, 256, 7), 'f')
        pixels[..., 1:] *= .4
        bright = billow.encode(pixels)
        faint = billow.encode(pixels*.25)
        for a, b in zip(bright, faint):
            np.testing.assert_array_equal(a[..., :3], b[..., :3])
            self.assertEqual(a[120, 120, 3], 255)
            self.assertEqual(b[120, 120, 3], 64)
            self.assertFalse(a[:, np.r_[:8, -8:0], 3].any())
            self.assertFalse(a[np.r_[:8, -8:0], :, 3].any())
            self.assertTrue(0 < a[12, 128, 3] < 255)

    def test_check_the_actual_atlas_boundaries_and_timeline(self):
        # A single opaque sample marks each live tile in row-major order.
        atlas = np.zeros((2048, 2048, 4), np.uint8)
        atlas[120::256, 128::256, 3] = 255
        atlas[120, 128, 3] = atlas[-136, -128, 3] = 0
        atlas[120, 128+7*256, 3] = 51
        self.assertAlmostEqual(billow.coverage([atlas]*3)[7], .2)
        with self.assertRaisesRegex(ValueError, 'opacity'):
            billow.coverage([atlas, atlas, np.zeros_like(atlas)])
        atlas[256, 300, 3] = 10
        with self.assertRaisesRegex(ValueError, 'guard band'):
            billow.coverage([atlas]*3)
        atlas[256, 300, 3] = 0
        atlas[244, 320:420, 3] = 75
        with self.assertRaisesRegex(ValueError, 'smoke floor'):
            billow.coverage([atlas]*3)
        atlas[244, 320:420, 3] = 0
        atlas[120+256, 128, 3] = 0
        with self.assertRaisesRegex(ValueError, 'missing frames'):
            billow.coverage([atlas]*3)

    def test_smoke_yields_the_first_second_to_the_surface_burst(self):
        # Smoke starts at .35 s. Sample the two tiles the emitter blends.
        curve = [billow.extinction(i) for i in range(64)]
        self.assertTrue(all(b >= a for a, b in zip(curve, curve[1:13])))
        for life in (10., 12., 14.):
            def fraction(age):
                return np.interp((age-.35)*63/life, range(64), curve)/max(curve)

            self.assertLess(fraction(.8), .025)
            self.assertLess(fraction(1.2), .22)
            self.assertGreater(fraction(2.625), .95)

    def test_retime_consumes_every_solver_frame_once(self):
        with patch('billow.directions', side_effect=lambda frame, strength: np.array(float(frame))), \
                patch('billow.encode', side_effect=float):
            seq = list(billow.exposure(iter((k,) for k in range(1, 81))))
        self.assertEqual(len(seq), 64)
        self.assertEqual((seq[0], seq[-1]), (1., 80.))
        self.assertTrue(np.all(np.diff(seq) > 0))
        self.assertGreater(seq[1]-seq[0], seq[-1]-seq[-2])
        self.assertEqual(billow.extinction(0), 0)
        self.assertEqual(billow.extinction(63), 0)
        self.assertTrue(all(billow.extinction(i) > 0 for i in range(1, 63)))
        with self.assertRaises(ValueError):
            billow.source_time(64)

class SmokeHandoff(unittest.TestCase):
    def test_inputs_match_the_current_shell_builder(self):
        path = Path(__file__).resolve().parents[2]/'unreal'/'build_vfx.py'
        tree = ast.parse(path.read_bytes())
        literals = {expr.targets[0].id: expr.value for expr in tree.body
                    if isinstance(expr, ast.Assign) and isinstance(expr.targets[0], ast.Name)}
        maps = ast.literal_eval(literals['TEXTURES'])
        self.assertEqual(maps['T_FxSmokeHeavy'], (kit.SMOKE[0], True))
        self.assertEqual({p for p, _ in maps.values()}, set(kit.KEEP) | {kit.SMOKE[0]})
        self.assertLessEqual(set(ast.literal_eval(literals['TEX_FLIPBOOKS']).values()), set(kit.KEEP))
        self.assertEqual(ast.literal_eval(literals['PIVOT']), dict(x=.5, y=billow.PIVOT/billow.N))

    def test_release_layout(self):
        record = json.loads(kit.INDEX.read_bytes())
        self.assertEqual(record['path'], 'Saved/Court/Billow904')
        self.assertEqual(set(record['sha256']), {*billow.FILES, 'smoke_heavy.json'})
        for pin in (record['combat'], *record['sha256'].values()):
            self.assertRegex(pin, r'\A[0-9a-f]{64}\Z')
        self.assertEqual(len(set(record['sha256'].values())), 4)

    def test_only_the_shell_smoke_changes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root/'Combat'/'Import'/'Textures'
            folder.mkdir(parents=True)
            src = root/'Billow904'
            src.mkdir()
            old = {}
            for name in (*kit.KEEP, *billow.FILES):
                data = b'original '+name.encode()
                old[name] = sha256(data).hexdigest()
                (folder/name).write_bytes(data)
            meta = dict(name='smoke_heavy', duration_s=8, resolution=144)
            record = json.dumps(dict(textures=old, effects=[meta])).encode()
            (folder.parent/'combat.json').write_bytes(record)
            new = {}
            for name in kit.SMOKE:
                data = b'new '+name.encode()
                if name.endswith('.json'):
                    data = json.dumps(dict(meta, resolution=224)).encode()
                new[name] = sha256(data).hexdigest()
                (src/name).write_bytes(data)
            pin = dict(path='Saved/Court/Billow904', sha256=new, combat=sha256(record).hexdigest())
            path = root/'release.json'
            path.write_text(json.dumps(pin), encoding='utf-8')
            out = root/'test'
            with patch.object(kit, 'INDEX', path):
                kit.stage(root, out)
                self.assertEqual({p.name for p in out.iterdir()}, set(kit.KEEP) | {'smoke_heavy.png'})
                for name in kit.KEEP:
                    self.assertEqual((out/name).read_bytes(), (folder/name).read_bytes())
                self.assertEqual((out/'smoke_heavy.png').read_bytes(), b'new smoke_heavy.png')
                self.assertEqual((folder/'smoke_heavy.png').read_bytes(), b'original smoke_heavy.png')
                with self.assertRaises(FileExistsError):
                    kit.stage(root, folder)
                for item in (folder/'dust_burst.png', src/'smoke_heavy_bbf.png', src/'smoke_heavy.png'):
                    before = item.read_bytes()
                    item.write_bytes(b'stale')
                    with self.assertRaises(ValueError):
                        kit.stage(root, root/'refused')
                    self.assertFalse((root/'refused').exists())
                    item.write_bytes(before)
                bad = json.dumps(dict(meta, resolution=224, duration_s=9)).encode()
                new['smoke_heavy.json'] = sha256(bad).hexdigest()
                (src/'smoke_heavy.json').write_bytes(bad)
                path.write_text(json.dumps(pin), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'playback'):
                    kit.stage(root, root/'refused')
