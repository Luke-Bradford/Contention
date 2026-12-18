"""Check the flow source and the controls sent to M_Vent."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

import vent_bake as bake
from vent_profile import profile
from vent_shader import SLOTS


class PenetrationSmoke(unittest.TestCase):
    def test_curl_and_tiling(self):
        with tempfile.TemporaryDirectory() as folder:
            bake.bake(Path(folder))
            with self.assertRaises(FileExistsError):
                bake.bake(Path(folder))
            with Image.open(Path(folder)/'T_Vent.png') as png:
                field = np.asarray(png).reshape(8, 64, 8, 64, 4).transpose(0, 2, 1, 3, 4)
                field = field.reshape(64, 64, 64, 4)
        np.testing.assert_array_equal(field, bake.field())
        values = field.astype(float)/255.
        self.assertTrue((values.std(axis=(0, 1, 2)) > .17).all())
        for axis in range(3):
            step = np.abs(values-np.roll(values, 1, axis))
            ratio = step.take(0, axis).mean()/step.mean()
            self.assertLess(abs(ratio-1.), .15)
        # The quantized field should still be dominated by rotation.
        div = sum((np.roll(values[..., k], -1, 2-k)-np.roll(values[..., k], 1, 2-k))
                  for k in range(3))
        self.assertLess(div.std(), .14)

    def test_controls_and_age(self):
        point = (0., 102., 140.)
        args = (point, (0., 1., 0.), (600., 0., 0.), (60., -40., 0.))
        for t in (0., 4.5, -1.):
            with self.assertRaises(ValueError):
                profile(*args, t)
        for t in (.1, .75, 1.5, 2., 3., 4.4):
            _, _, values = profile(*args, t)
            self.assertEqual(len(values), len(SLOTS[bake.NAME]))
            self.assertEqual(len(values), 17)
            self.assertTrue(all(0 <= p < 2048**2 for p in values[:9]))
            self.assertEqual(values[12:14], [max(0., t-3.), min(1.5, t)])
            self.assertGreater(min(values[9:12]), .40+1.1*values[13])
