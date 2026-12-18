import math
import unittest

import numpy as np

from hull_fire import DROP, HEIGHT, MAX_LEAN, SLOTS, NAME, WIDTH, cue, placement
from hull_heat import atlas, grade, pulses, radiation


class WreckField(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((64, 48, 56), np.uint8)
        self.frame[2:11, 18:25, 15:37] = 200
        self.frame[9:24, 20:24, 24:32] = 18

    def test_exposed_gas_and_insulated_edges(self):
        field = grade(self.frame)
        self.assertEqual(field.shape, (48, 40, 48, 4))
        self.assertGreater(field[3, 20, 24, 1], 0)
        self.assertGreater(field[18, 20, 24, 2], field[12, 20, 24, 2])
        self.assertEqual(field[18, 20, 24, 0], 0)
        self.assertTrue(np.all(field[..., :3] <= field[..., 3:]))
        self.assertFalse(grade(np.zeros_like(self.frame)).any())
        full = grade(np.full_like(self.frame, 255))
        for axis in range(3):
            self.assertFalse(np.take(full, [0, -1], axis=axis).any())
        with self.assertRaises(ValueError):
            grade(self.frame[:, :, :-1])

    def test_sheet_order_and_pulses(self):
        frames = np.repeat(self.frame[None], 64, axis=0)
        for i, f in enumerate(frames):
            f[2:11, 18:25, 15:37] = 70+i*2
        sheet, light = atlas(frames)
        self.assertEqual(sheet.shape, (1920, 3072, 4))
        for i in (0, 1, 3, 4, 15, 16, 31, 32, 63):
            actual = grade(frames[i])
            for level in range(48):
                row, col = divmod((i//16)*48+level, 16)
                y, x = row*160 + (i//4%4)*40, col*192 + (i%4)*48
                np.testing.assert_array_equal(sheet[y:y+40, x:x+48], actual[level])
        self.assertEqual(len(light), 64)
        self.assertEqual(light[0]['gain'], .75)
        self.assertEqual(light[-1]['gain'], 1.)
        with self.assertRaises(ValueError):
            atlas(frames[:-1])
        with self.assertRaises(ValueError):
            radiation(np.zeros_like(actual))
        with self.assertRaises(ValueError):
            pulses([(1., .5)]*64)


class WreckCue(unittest.TestCase):
    def call(self, **changes):
        args = dict(socket_m=(100., -3., 4.), seconds=0., phase=0., heat=1., wind=(6., -8.),
                    rise_mps=3., light=[{'gain': .75+i/252, 'rise': .25} for i in range(64)],
                    oil=1., bottom=0., top=HEIGHT, sky=.8, sun=(.6, .5))
        return cue(**{**args, **changes})

    def test_lean_and_bounds(self):
        for wind in ((0., 0.), (1., -1.), (-3., 4.), (6., -8.)):
            centre, size, params, lamp, power = self.call(wind=wind)
            self.assertEqual(len(SLOTS[NAME]), len(params))
            lean = params[2:4]
            self.assertAlmostEqual(math.hypot(*lean), min(MAX_LEAN, math.hypot(*wind)/3))
            self.assertEqual(size[2], HEIGHT)
            self.assertAlmostEqual(centre[2]-HEIGHT/2, 4.-DROP)
            self.assertAlmostEqual(power, .75)
            for i, pin in enumerate((100., -3.)):
                for z in (0., DROP, HEIGHT):
                    offset = pin+lean[i]*(z-DROP)-centre[i]
                    self.assertLessEqual(abs(offset)+WIDTH*.5, size[i]*.5+1.e-10)
                    if z == DROP:
                        self.assertAlmostEqual(offset+(HEIGHT*.5-DROP)*lean[i], 0.)
                self.assertAlmostEqual(lamp[i]-pin, lean[i]*(lamp[2]-4.))

    def test_wrap_and_tail(self):
        self.assertAlmostEqual(self.call(phase=63.5/64)[4], .875)
        self.assertAlmostEqual(self.call(phase=1.)[4], self.call()[4])
        self.assertNotEqual(self.call(seconds=2.5)[2][5], self.call()[2][5])
        tail = self.call(heat=0., bottom=5.)
        self.assertEqual(tail[4], 0.)
        self.assertEqual(tail[2][6], 1.)
        self.assertEqual(tail[2][-2:], (5., HEIGHT))
        # The two phases advance from the original clock when re-entering view.
        aged = self.call(seconds=1234., phase=.5)[2]
        self.assertAlmostEqual(aged[0], (.5+1234./2.5)%1)
        self.assertAlmostEqual(aged[5], (.5+1234.*12/64)%1)
        self.assertEqual(self.call(seconds=1234., phase=.5, heat=0.)[2][5], aged[5])
        self.assertNotEqual(aged[0], self.call(seconds=1234., phase=.8)[2][0])

    def test_bad_inputs(self):
        for k, bad in (('wind', (math.inf, 0.)), ('rise_mps', 0.), ('sun', (1., 1.)),
                       ('heat', 1.1), ('seconds', -1.), ('oil', -.1), ('bottom', -1.),
                       ('top', HEIGHT+.01), ('sky', 2.), ('phase', math.nan), ('light', [])):
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.call(**{k: bad})
        with self.assertRaises(ValueError):
            placement((0., 0., 0.), (.9, 0.))
        with self.assertRaises(ValueError):
            self.call(bottom=5., top=4.)
