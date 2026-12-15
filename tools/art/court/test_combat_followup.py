import unittest
import numpy as np
from combat_followup import CUES, SMOKE, LOOPS, frame


class Effects(unittest.TestCase):
    def test_clips_and_borders(self):
        self.assertEqual(set(CUES), {'flash_rifle', 'flash_mg', 'flash_tank', 'puff_dirt',
                         'puff_wood', 'puff_metal', 'puff_brick', 'collapse_dust', 'building_fire',
                         'building_smoke', 'oil_column', 'cookoff_jet'})
        for name in CUES:
            layers = frame(name, 24)
            self.assertEqual(set(layers), {'', '_rlt', '_bbf'} if name in SMOKE else {''})
            a = layers[''][..., 3]
            self.assertGreater(a.max(), 64)
            self.assertFalse(a[[0, -1], :].any() or a[:, [0, -1]].any())
            for layer in layers.values():
                self.assertEqual(layer.shape, (256, 256, 4))
                np.testing.assert_array_equal(layer[..., 3], a)
            if name not in LOOPS:
                self.assertFalse(frame(name, 63)[''][..., 3].any())

    def test_seam(self):
        for name in LOOPS:
            last, first, second = [frame(name, n)[''][..., 3].astype(float) for n in (63, 0, 1)]
            self.assertLess(np.mean(abs(last-first)), 2*np.mean(abs(second-first)))
            self.assertTrue(first.any())
