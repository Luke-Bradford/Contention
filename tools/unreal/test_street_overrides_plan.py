import unittest

import street_overrides_plan as plan


def run_hlsl(code, **inputs):
    """Evaluate a Custom node body of these two formulas: the HLSL calls the plan uses, as Python (LP is (x, y, z))."""
    lp = inputs["LP"]
    scope = {"smoothstep": plan.smooth, "lerp": lambda a, b, t: a + (b - a) * t, "LP_xy": lp[:2], "LP_z": lp[2],
             "length": lambda v: (v[0] ** 2 + v[1] ** 2) ** 0.5}
    lines = code.replace("float ", "").replace("LP.xy", "LP_xy").replace("LP.z", "LP_z").split("\n")
    lines[-1] = "result = " + lines[-1][len("return "):]
    exec("\n".join(lines).rstrip(";").replace(";\n", "\n"), scope)
    return scope["result"].rstrip() if isinstance(scope["result"], str) else scope["result"]


class HlslParityTest(unittest.TestCase):
    def test_the_crater_node_gives_what_crater_alpha_does(self):
        code = plan.crater_hlsl(230.0)
        for x, y in ((0.0, 0.0), (80.0, 60.0), (140.0, 0.0), (0.0, -180.0), (230.0, 0.0), (400.0, 10.0)):
            self.assertAlmostEqual(run_hlsl(code, LP=(x, y, 0.0)), plan.crater_alpha(x, y, 230.0), places=9)

    def test_the_trunk_node_gives_what_trunk_light_does(self):
        code = plan.trunk_hlsl()
        for z in (0.0, 220.0, 400.0, 650.0, 1400.0):
            self.assertAlmostEqual(run_hlsl(code, LP=(0.0, 0.0, z)), plan.trunk_light(z), places=9)


class FlagsTest(unittest.TestCase):
    def test_trees_stay_out_of_the_distance_fields(self):
        self.assertEqual(plan.TREE_FLAGS, {"affect_distance_field_lighting": False})


    def test_trees_are_nanite_meshes(self):
        self.assertIs(plan.TREE_NANITE, True)


class CraterTest(unittest.TestCase):
    def test_the_pit_shows_and_the_apron_is_gone(self):
        self.assertEqual(plan.crater_alpha(0.0, 0.0, 230.0), 1.0)
        self.assertEqual(plan.crater_alpha(230.0, 0.0, 230.0), 0.0)
        self.assertEqual(plan.crater_alpha(0.0, -230.0 * 0.96, 230.0), 0.0)

    def test_it_falls_off_with_distance_in_every_direction(self):
        a = [plan.crater_alpha(x, 0.0, 230.0) for x in (0.0, 100.0, 150.0, 200.0, 230.0)]
        self.assertEqual(a, sorted(a, reverse=True))
        self.assertAlmostEqual(plan.crater_alpha(100.0, 100.0, 230.0), plan.crater_alpha(141.4213562, 0.0, 230.0), places=6)

    def test_the_hlsl_carries_the_same_constants(self):
        code = plan.crater_hlsl(230.0)
        self.assertIn("/ 230.000", code)
        self.assertIn(f"smoothstep({plan.FADE_AT[0]:.3f}, {plan.FADE_AT[1]:.3f}, d)", code)

    def test_a_flat_crater_is_refused(self):
        with self.assertRaises(ValueError):
            plan.crater_hlsl(0.0)


class TrunkTest(unittest.TestCase):
    def test_the_foot_is_dimmed_and_the_crown_is_not(self):
        self.assertEqual(plan.trunk_light(0.0), plan.TRUNK_DARK)
        self.assertEqual(plan.trunk_light(plan.TRUNK_FOOT_CM), plan.TRUNK_DARK)
        self.assertEqual(plan.trunk_light(plan.TRUNK_UP_CM), 1.0)
        self.assertEqual(plan.trunk_light(1400.0), 1.0)

    def test_it_brightens_with_height(self):
        v = [plan.trunk_light(z) for z in (0.0, 300.0, 400.0, 500.0, 700.0)]
        self.assertEqual(v, sorted(v))

    def test_the_hlsl_carries_the_same_constants(self):
        code = plan.trunk_hlsl()
        self.assertIn(f"lerp({plan.TRUNK_DARK:.3f}, 1.0", code)
        self.assertIn(f"smoothstep({plan.TRUNK_FOOT_CM:.1f}, {plan.TRUNK_UP_CM:.1f}, LP.z)", code)


if __name__ == "__main__":
    unittest.main()
