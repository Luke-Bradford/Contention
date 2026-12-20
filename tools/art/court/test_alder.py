"""Plant export checks with no editor, Blender or private delivery."""

import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from alder_mesh import plants, hedge_mask


class Alder(TestCase):
    def test_fan_and_twig(self):
        leaf = [(0, 1, 2), (0, 2, 3)]
        tip = [(4, 5, 7), (5, 6, 7), (6, 4, 7)]
        mask = hedge_mask(range(8), np.asarray(leaf + tip))
        self.assertEqual(mask.tolist(), [True]*4 + [False]*4)
        # A clod can start with the same two triangles but has a connected rim.
        self.assertFalse(hedge_mask(range(5), np.asarray(leaf + [(0, 3, 4)])).any())

    def test_release(self):
        release = json.loads(Path(__file__).with_name("alder_release.json").read_bytes())
        counts = {}
        standing = {}
        for name, slot, (xyz, tri, paint), leaf in plants():
            self.assertNotIn(name, counts)
            self.assertEqual((len(leaf), 3), xyz.shape)
            self.assertEqual(xyz.shape, paint.shape)
            self.assertTrue(np.isfinite(xyz).all() and np.isfinite(paint).all())
            tagged = leaf[tri]
            self.assertTrue((tagged == tagged[:, :1]).all(), name)
            self.assertTrue(tagged.any(), name)
            woody = name.startswith(("SM_hedge", "SM_shrub", "SM_tree", "SM_Reed_Thorn", "SM_Reed_Briar"))
            self.assertEqual(not tagged.all(), woody, name)
            if slot == "Bough" and name.startswith("SM_tree"):
                if name.endswith("_down"):
                    np.testing.assert_array_equal(leaf, standing[name[:-5]])
                else:
                    standing[name] = leaf
            counts[name] = [len(tri), int(tagged[:, 0].sum())]
        self.assertEqual(32, len(counts))
        self.assertEqual(release["meshes"], counts)
