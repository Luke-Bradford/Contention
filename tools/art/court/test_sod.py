"""Local contact and plant placement checks without the private UE assets."""

from math import pi
from pathlib import Path
import random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from alloy_surface import surface

from sod_ground import CONTACT, LAID, PASTURE, laid_grass, patches
from thicket_ground import LAID as STALKS, PASTURE as HEADLAND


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

    def test_belts_turn_without_filling_the_centre(self):
        def unloaded(x, y):
            return 0.

        self.assertEqual(laid_grass([], unloaded), {})
        origin = (350., 778., 0.)
        run = laid_grass([origin], unloaded)
        self.assertFalse(any(laid_grass([origin], lambda x, y: 1.).values()))
        self.assertEqual(run, laid_grass([origin, origin], unloaded))
        turn = laid_grass([(350., 778., pi/2)], unloaded)
        x, y = 350*8, 778*8
        self.assertNotIn((x, y), run)
        self.assertNotIn((x, y), turn)
        for side in (-1, 1):
            self.assertEqual(run[x, y+side*12], 255)
            self.assertNotIn((x+side*12, y), run)
            self.assertEqual(turn[x+side*12, y], 255)
            self.assertNotIn((x, y+side*12), turn)
            self.assertLess(run[x, y+side*15], 255)
        self.assertNotIn("Mud", LAID)
        self.assertNotIn("Clay", LAID)

    def test_shader_compilation(self):
        compiler = shutil.which("dxc")
        if compiler is None:
            self.skipTest("Run with DirectX Shader Compiler on PATH")
        # Use the same assembled HLSL that the engine custom nodes receive.
        inputs = """
float3 Prior, TrackData, Grass, GrassB, Lane, Mud, Mask, Field, Clay, Stones, Strip, Growth;
float Dry, Amount, Press;
float2 AreaUV, Verge;
float4 main() : SV_Target {
"""
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name, code in (("parked", surface()), ("sod", surface(PASTURE, LAID)),
                               ("headland", surface(HEADLAND, STALKS)), ("tracks", CONTACT)):
                with self.subTest(shader=name):
                    path = root / (name+".hlsl")
                    path.write_text(inputs + code + "\n}\n", encoding="utf8")
                    subprocess.run([compiler, "-T", "ps_6_0", "-E", "main", "-Fo", root/(name+".dxil"), path],
                                   check=True, cwd=root)

    def test_layer_contract(self):
        self.assertIn("if (!any(mark)) return float4(Prior.rgb,Dry.r);", CONTACT)
        self.assertIn("saturate(Amount)", CONTACT)
        self.assertNotIn("Texture2D", CONTACT + PASTURE)
        for term in ("Mask.b", "Lane.g", "Growth.b", "Grass.g", "Strip.r", "Clay.rgb", "Stones.rgb", "Mud.rgb"):
            self.assertIn(term, CONTACT)
