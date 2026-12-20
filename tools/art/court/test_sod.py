"""Local contact and plant placement checks without the private UE assets."""

import random
import unittest

from sod_ground import CONTACT, PASTURE, patches


class Profile:
    def node(self, x, y):
        # A bank, wheel path and low ditch running north to south.
        return (-22 if x < 2796 else 0), (255 if 2799 < x < 2804 or y == 6224 else 0), 0, 0


class Sod(unittest.TestCase):
    def test_roots_avoid_lane_and_ditch(self):
        plants = [[i % 4, 350., 778., -.36, .8, .55] for i in range(24)]
        profile = Profile()
        state = random.getstate()
        rows = list(patches(profile, plants))
        self.assertEqual(rows, list(patches(profile, plants)))
        self.assertEqual(random.getstate(), state)
        self.assertGreater(len(rows), 6)
        self.assertEqual({r[0].split("_")[0] for r in rows}, {"Bent", "Straw"})
        for name, x, y, _, width, height in rows:
            self.assertIn(name, {"Bent_0", "Bent_1", "Straw_0", "Straw_1"})
            mm, apron, _, _ = profile.node(round(8*x), round(8*y))
            self.assertFalse(apron)
            self.assertGreaterEqual(mm, -8)
            self.assertTrue(0. < width < .8)
            self.assertTrue(0. < height < .55)

    def test_skip_small_and_unrelated_plants(self):
        rows = [[k, 350., 778., 0., w, .56] for k, w in [(0, .4), (4, .9), (7, .9)]]
        rows.append([1, 880., 950., .3, .7, .56])
        self.assertFalse(list(patches(Profile(), rows * 10)))

    def test_no_growth_outside_surveyed_banks(self):
        class WithoutLane:
            def node(self, x, y):
                return 0, 0, 0, 0

        self.assertFalse(list(patches(WithoutLane(), [[0, 350., 776., .1, .71, .44]] * 40)))

    def test_layer_contract(self):
        self.assertIn("if (!any(mark)) return float4(Prior.rgb,Dry.r);", CONTACT)
        self.assertIn("saturate(Amount)", CONTACT)
        self.assertNotIn("Texture2D", CONTACT + PASTURE)
        for term in ("Mask.b", "Lane.g", "Growth.b", "Grass.g", "Strip.r", "Clay.rgb", "Stones.rgb", "Mud.rgb"):
            self.assertIn(term, CONTACT)
