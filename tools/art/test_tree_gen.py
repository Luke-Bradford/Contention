"""Tests of the autumn tree set's geometry (#733). Run: python -m unittest tools/art/test_tree_gen.py (no Blender: tree_gen.py is pure numpy)."""
import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "vegetation"))
import tree_gen as T  # noqa: E402


class Plants(unittest.TestCase):
    def test_same_seed_same_tree(self):
        p = T.broadleaf_params(2)
        a, b = T.build_plant(p, 5, 1.0), T.build_plant(p, 5, 1.0)
        self.assertEqual(a["leaf"].verts, b["leaf"].verts)
        self.assertEqual(a["bark"].verts, b["bark"].verts)

    def test_six_shapes_are_different_and_inside_their_envelope(self):
        widths = set()
        for shape in range(6):
            p = T.broadleaf_params(shape)
            m = T.build_plant(p, 11 + shape, 1.0)
            pts = np.array(m["leaf"].verts)
            self.assertGreater(len(pts), 200, f"shape {shape} has leaves")
            w, z0, z1 = T.crown_box(p)
            self.assertLess(np.abs(pts[:, :2]).max(), w * 0.8, "leaf cards stay near the crown envelope")
            self.assertLess(pts[:, 2].max(), z1 + 1.5)
            widths.add(round(w, 1))
        self.assertGreaterEqual(len(widths), 5, "the shapes differ in width")

    def test_leaf_state_changes_the_card_count_not_the_branches(self):
        p = T.broadleaf_params(0)
        full, thin, bare = (T.build_plant(p, 7, d) for d in (1.0, 0.7, 0.1))
        self.assertGreater(full["leaf"].triangles(), thin["leaf"].triangles())
        self.assertGreater(thin["leaf"].triangles(), 3 * bare["leaf"].triangles())
        self.assertEqual(full["bark"].verts, thin["bark"].verts)

    def test_a_bare_crown_shows_its_branches(self):
        pb = T.broadleaf_params(0, state_bare=True)
        pf = T.broadleaf_params(0)
        self.assertGreater(T.build_plant(pb, 7, 0.1)["bark"].triangles(), T.build_plant(pf, 7, 1.0)["bark"].triangles() * 0.6)

    def test_low_mesh_is_lighter_and_keeps_the_limbs_only(self):
        p = T.broadleaf_params(1)
        hi, lo = T.build_plant(p, 3, 1.0), T.build_plant(p, 3, 1.0, 1)
        self.assertLess(lo["bark"].triangles() + lo["leaf"].triangles(), 0.4 * (hi["bark"].triangles() + hi["leaf"].triangles()))

    def test_trunk_is_thicker_at_the_base_than_the_tips(self):
        pos, parent, radius = T.grow(np.random.default_rng(1), T.broadleaf_params(0))
        self.assertGreater(radius[0], 8 * radius[-1])
        self.assertTrue(all(radius[parent[i]] >= radius[i] - 1e-9 for i in range(len(pos)) if parent[i] >= 0), "pipe model: a parent is never thinner than a child")

    def test_faces_index_real_vertices_and_uvs_follow(self):
        for m in (T.build_plant(T.broadleaf_params(4), 2, 1.0), T.conifer(1, 0)):
            for slot in ("bark", "leaf"):
                s = m[slot]
                self.assertEqual(len(s.verts), len(s.uvs))
                self.assertEqual(len(s.verts), len(s.colors))
                self.assertTrue(all(0 <= i < len(s.verts) for f in s.faces for i in f))

    def test_leaf_uvs_stay_in_their_atlas_tile(self):
        m = T.build_plant(T.broadleaf_params(0), 1, 1.0)
        for u, v in m["leaf"].uvs:
            self.assertTrue(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0)

    def test_conifer_tiers_get_narrower_towards_the_top(self):
        m = T.conifer(1, 0)
        pts = np.array(m["leaf"].verts)
        low, high = pts[pts[:, 2] < 4.0], pts[pts[:, 2] > 11.0]
        self.assertGreater(np.hypot(low[:, 0], low[:, 1]).max(), 1.8 * np.hypot(high[:, 0], high[:, 1]).max())

    def test_shrubs_hedges_and_scrub_are_low(self):
        for form in ("shrub_round", "shrub_tall", "hedge", "scrub"):
            p, h = T.shrub_params(form)
            m = T.build_plant(p, 4, 1.0)
            self.assertLess(np.array(m["leaf"].verts)[:, 2].max(), h * 1.4)


if __name__ == "__main__":
    unittest.main()
