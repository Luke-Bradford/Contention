"""Tests of the tree placement (#733). Run: python -m unittest tools/unreal/test_town_edge_treeplan.py

The meshes are described by Saved/TownEdge/trees/set.json (made by tools/art/vegetation/autumn_set.py); the tests use a small stand-in of the same shape, so they
need neither Blender nor the engine."""
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import town_edge_treeplan as TP  # noqa: E402


def entries():
    e = {}
    shapes = {0: (6.8, 3.6, 9.6, 10.0), 1: (5.3, 2.4, 11.8, 12.0), 2: (10.3, 4.6, 10.7, 11.0), 3: (3.4, 2.3, 13.0, 13.0), 4: (6.0, 4.0, 10.0, 10.5), 5: (8.0, 4.4, 10.8, 11.5)}
    for s, (w, z0, z1, h) in shapes.items():
        for st in ("full", "thin", "bare"):
            for lod in ("", "_lo"):
                e[f"tree_s{s}_{st}{lod}"] = {"crown_width_m": w, "crown_z0": z0, "crown_z1": z1, "height_m": h, "triangles": 5000}
    for f, h in ((0, 15.0), (1, 11.0)):
        for lod in ("", "_lo"):
            e[f"conifer_c{f}{lod}"] = {"crown_width_m": 5.0, "crown_z0": 1.5, "crown_z1": h, "height_m": h, "triangles": 300}
    for f in ("shrub_round", "shrub_tall", "hedge", "scrub"):
        for st in ("full", "bare"):
            for lod in ("", "_lo"):
                e[f"plant_{f}_{st}{lod}"] = {"crown_width_m": 2.0, "crown_z0": 0.1, "crown_z1": 1.5, "height_m": 1.5, "triangles": 800}
    return e


E = entries()
DIMS = TP.crown_dims(E)
EYE = (50.0, -75.0)


def tree(**kw):
    o = {"id": "t", "base_world": (10.0, 90.0), "crown_width_m": 7.0, "crown_z0": 3.0, "crown_z1": 11.0, "tone": "ochre", "leaf": 0.7, "crown_srgb": (130, 108, 80)}
    o.update(kw)
    return o


class Register(unittest.TestCase):
    def test_a_tall_narrow_crown_gets_a_column_and_a_wide_low_one_a_spreading_tree(self):
        counts = {"narrow": {}, "wide": {}}
        for i in range(200):
            n = TP.register_tree(tree(crown_width_m=3.2, crown_z1=13.0, crown_z0=2.0), E, DIMS, random.Random(i), EYE, 14.0)
            w = TP.register_tree(tree(crown_width_m=11.0, crown_z1=9.5, crown_z0=4.0), E, DIMS, random.Random(i), EYE, 14.0)
            counts["narrow"][n["mesh"].split("_")[1]] = counts["narrow"].get(n["mesh"].split("_")[1], 0) + 1
            counts["wide"][w["mesh"].split("_")[1]] = counts["wide"].get(w["mesh"].split("_")[1], 0) + 1
        self.assertEqual(max(counts["narrow"], key=counts["narrow"].get), "s3")
        self.assertEqual(max(counts["wide"], key=counts["wide"].get), "s2")

    def test_the_crown_is_as_wide_and_the_tree_as_tall_as_the_register_says(self):
        o = tree(crown_width_m=8.0, crown_z1=10.0)
        inst = TP.register_tree(o, E, DIMS, random.Random(1), EYE, 14.0)
        shape = int(inst["mesh"].split("_s")[1][0])
        w0, _h0, t0, _z0 = DIMS[shape]
        self.assertAlmostEqual(w0 * inst["scale"][0], 8.0, delta=0.9)
        self.assertAlmostEqual(t0 * inst["scale"][2], 10.0, delta=3.0)
        self.assertEqual(inst["z"], 0.0)          # it stands on the ground

    def test_no_crown_is_larger_than_the_cap(self):
        inst = TP.register_tree(tree(crown_width_m=30.0), E, DIMS, random.Random(2), EYE, 12.0)
        shape = int(inst["mesh"].split("_s")[1][0])
        self.assertLessEqual(DIMS[shape][0] * inst["scale"][0], 12.0 * 1.06)

    def test_leaf_state_follows_tone_and_colour(self):
        self.assertEqual(TP.register_tree(tree(tone="bare"), E, DIMS, random.Random(1), EYE, 14.0)["state"], "bare")
        self.assertTrue(TP.register_tree(tree(tone="bare"), E, DIMS, random.Random(1), EYE, 14.0)["mesh"].endswith("_bare") or "_bare_" in TP.register_tree(tree(tone="bare"), E, DIMS, random.Random(1), EYE, 14.0)["mesh"])
        self.assertEqual(TP.state_from_colour("ochre", (170, 96, 60)), "rust")
        self.assertEqual(TP.state_from_colour("ochre", (110, 112, 70)), "green")
        self.assertEqual(TP.state_from_colour("ochre", (130, 108, 80)), "gold")

    def test_a_conifer_stays_a_conifer(self):
        inst = TP.register_tree(tree(tone="conifer", crown_z1=14.0), E, DIMS, random.Random(1), EYE, 14.0)
        self.assertTrue(inst["mesh"].startswith("conifer_c"))

    def test_near_trees_get_the_full_mesh_and_far_ones_the_low_one(self):
        near = TP.register_tree(tree(base_world=(40.0, 10.0)), E, DIMS, random.Random(3), EYE, 14.0)
        far = TP.register_tree(tree(base_world=(-300.0, 500.0)), E, DIMS, random.Random(3), EYE, 14.0)
        self.assertFalse(near["mesh"].endswith("_lo"))
        self.assertTrue(far["mesh"].endswith("_lo"))

    def test_every_mesh_a_plan_can_name_exists_in_the_set(self):
        rng = random.Random(0)
        for tone in TP.STATE_WEIGHTS:
            for i in range(300):
                inst = TP.group_tree(rng, tone, rng.uniform(-300, 300), rng.uniform(0, 500), rng.uniform(5, 14), rng.uniform(3, 12), DIMS, EYE, E, conifer_share=0.15)
                self.assertIn(inst["mesh"], E)
        for form in ("shrub_round", "shrub_tall", "hedge", "scrub"):
            for st in ("green", "gold", "rust", "dry", "bare"):
                self.assertIn(TP.plant_instance(rng, form, st, 0.0, 0.0, EYE)["mesh"], E)

    def test_group_states_are_mixed_and_same_seed_same_trees(self):
        def run(seed):
            r = random.Random(seed)
            return [TP.group_tree(r, "ochre", 0.0, 0.0, 9.0, 7.0, DIMS, EYE, E) for _ in range(80)]
        self.assertEqual(run(4), run(4))
        self.assertGreaterEqual(len({i["state"] for i in run(4)}), 3)
        self.assertGreaterEqual(len({i["mesh"] for i in run(4)}), 8)       # shapes and states vary: no row of clones


if __name__ == "__main__":
    unittest.main()
