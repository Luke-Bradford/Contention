"""The A/B controls must still represent the three released effects."""

from hashlib import sha256
import unittest

import numpy as np

import brew
import brew_shader
import coal_check
import coal_shader as coal
import eject
import hull_fire
import hull_shader


class Exposure(unittest.TestCase):
    def test_unchanged_controls(self):
        controls = {**hull_shader.SHADERS, **brew_shader.SHADERS, **eject.CODE}
        self.assertEqual({k: sha256(s.encode()).hexdigest() for k, s in controls.items()}, {
            "HullFire": "1e71d67dcc137447ca5e870c9bf95257a159051e9fddef34659f5a67710797a1",
            "Brew": "510c336c6effa8a4b2296b09896d2760580ccca19999003cef165e071face121",
            "road": "36638b56bbdbd82f44359d542b7043d551357a14188d0c7cd1562da963dd13ce",
            "verge": "df5df40ecd74dd3e6ec8a9ff7e0d429edf7b4f24816a505a97ebcecc04b2285d",
        })
        self.assertEqual(set(coal.SHADERS), {"HullFire", "Brew", "verge"})
        for name, code in coal.SHADERS.items():
            self.assertEqual(code.count("View.OneOverPreExposure"), 1)
            if name == "verge":
                self.assertTrue(code.rstrip().endswith(
                    "return float4((pigment*lit+remain*deposit*cover)*Light*View.OneOverPreExposure/max(alpha,1e-6),alpha);"))
            else:
                self.assertTrue(code.rstrip().endswith(
                    "return float4(light*View.OneOverPreExposure/max(.0001,1.-through),1.-through);"))
            self.assertEqual(code.count("SampleLevel("), controls[name].count("SampleLevel("))
            original = code.replace(coal.GAIN, "")
            for hook in (coal.FOOT, coal.ROLL, coal.SCATTER):
                original = original.replace(hook, "")
            self.assertEqual(original, controls[name])

    def test_handover(self):
        for name in ("HullFire", "Brew"):
            self.assertIn(coal.GAS, coal.SHADERS[name])
            self.assertTrue(coal.SHADERS[name].endswith(coal.FINISH))
        self.assertEqual(brew.SLOTS["Brew"][:11], hull_fire.SLOTS["HullFire"])
        values = tuple(range(11))
        self.assertEqual(brew.instance(values, brew.END, .814, brewed=True), values+(0.,)*3)

    def test_sample_regions(self):
        for height in (40, 150):
            hot, upper = coal_check.masks(height)
            self.assertFalse(np.any(hot & upper))
            self.assertTrue(upper.any() and hot.any())
            rgb = np.zeros((1080, 1920, 3), dtype=np.uint8)
            rgb[hot] = (20, 80, 170)
            rgb[upper] = (32, 31, 30)
            self.assertEqual(coal_check.measure(rgb, hot, upper)[2], 0)
            rgb[hot] = (235, 98, 50)
            soot, flame, count = coal_check.measure(rgb, hot, upper)
            np.testing.assert_array_equal(soot, (32, 31, 30))
            np.testing.assert_array_equal(flame, (235, 98, 50))
            self.assertEqual(count, hot.sum())
            with self.assertRaises(ValueError):
                coal_check.measure(rgb[::2], hot, upper)
