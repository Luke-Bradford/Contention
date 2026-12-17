"""The crossing keeps the walk cycle, both grips and its in-place root."""
from copy import deepcopy
import math
import unittest

import vale_brush as brush
import vale_stride as gait


class Brush(unittest.TestCase):
    def test_continuous(self):
        for role in gait.ROLES:
            keys = [brush.angles(role, k) for k in range(gait.INTERVALS+1)]
            self.assertLess(math.dist(keys[0], keys[-1]), 1e-6)
            self.assertLess(max(math.dist(a, b) for a, b in zip(keys, keys[1:])), 2)
            self.assertTrue(all(p < -10 and 19 < y < 29 and 3 < r < 9 for p, y, r in keys))
        for role, key in [('unknown', 0), ('rifle', -1), ('rifle', 46), ('rifle', .5)]:
            with self.assertRaises(ValueError):
                brush.angles(role, key)

    def test_preview_clock(self):
        for key in range(60):
            i, j, t = brush.preview_sample(key)
            self.assertTrue(0 <= i <= j <= 45)
            self.assertAlmostEqual(i + t*(j-i), key*45/59)
        for key in (-1, 60, .5):
            with self.assertRaises(ValueError):
                brush.preview_sample(key)

    def test_motion(self):
        walk = {joint: [(0, 0, 0)]*46 for joint in gait.JOINTS}
        for foot in gait.FEET:
            walk[foot][18] = (0, 45, 0)
        walk['head'] = [(0, 0, 170)]*46
        walk['hand_l'] = [(0, 25, 120)]*46
        crouched = deepcopy(walk)
        crouched['head'] = [(0, 14, 162)]*46
        brush.check_motion(walk, crouched, crouched)
        for joint, error in [('head', 'duck'), ('hand_l', 'grip'), ('ball_r', 'step'), ('root', 'Root')]:
            changed = deepcopy(crouched)
            changed[joint][17] = (0, 0, 170)
            with self.assertRaisesRegex(ValueError, error):
                brush.check_motion(walk, changed)
        changed = deepcopy(crouched)
        changed['head'][17] = (0, 10, 160)
        with self.assertRaisesRegex(ValueError, 'after load'):
            brush.check_motion(walk, changed, crouched)
