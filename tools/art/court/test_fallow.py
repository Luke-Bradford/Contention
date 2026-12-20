"""Ground restrictions for the Vale idle strips. No private assets required."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from fallow import apply, cover, export, IDLE
from furrow import boundaries
from silt_inputs import HERE


class IdleStrips(unittest.TestCase):
    def test_allocations(self):
        root = HERE.parents[2]
        world = json.loads((root / "data/maps/brodek_vale/map.json").read_bytes())
        owner, _, _, kinds = boundaries(world)
        self.assertEqual(tuple(np.flatnonzero(kinds == 4)), IDLE)
        self.assertEqual(tuple(n-1 for n in IDLE), (3, 7, 11, 16, 20))
        for i in IDLE:
            self.assertTrue(np.any(owner == i))

    def test_protected_areas(self):
        # Each exclusion has its own column. Hit both sides of the row batch boundary.
        owner = np.full((197, 10), IDLE[0], dtype='uint8')
        owner[:, 1:5] = [0, 1, 2, 3]
        margin = np.full_like(owner, 255)
        margin[:, 5] = 136
        marks = np.zeros((*owner.shape, 3), dtype='uint8')
        marks[:, 6, 0] = 255
        marks[:, 7, 1] = 1
        marks[:, 8, 2] = 1
        colour = np.zeros_like(marks)
        mix = np.full_like(marks, 3)
        with patch("fallow.boundaries", return_value=(owner, margin, np.zeros(22), None)):
            apply({}, marks, colour, mix)
        self.assertFalse(np.any(colour[:, 1:-1]))
        self.assertTrue(np.all(mix[:, 1:-1] == 3))
        self.assertTrue(np.all(mix[..., 2] == 3))
        self.assertTrue(np.all(colour[:, [0, -1]] > 0))
        self.assertTrue(np.all(mix[:, [0, -1], 0] != 3))

    def test_cover_follows_bearing(self):
        # Check sub-metre variation and that changing the working direction affects both maps.
        x = np.arange(160, dtype=float) / 4. + 340.
        y = np.full(x.shape, 750.)
        idx = np.full(x.shape, 12, dtype='uint8')
        dry = np.zeros(x.shape)
        a, r = cover(x, y, dry, idx, dry)
        b, s = cover(x, y, dry+1., idx, dry)
        self.assertGreater(np.std(np.diff(a[:, 0])), 3.)
        self.assertGreater(np.mean(abs(a-b)), 1.)
        self.assertGreater(np.mean(abs(r-s)), 1.)
        for result in (a, b, r, s):
            self.assertTrue(np.all(np.isfinite(result)))
        for result in (r, s):
            self.assertGreaterEqual(result.min(), 0.)
            self.assertLessEqual(result.max(), 255.)

    def test_reject_prior_before_output(self):
        with TemporaryDirectory() as name:
            d = Path(name)
            source = d / "map.json"
            source.write_bytes(b"{}")
            (d / "ground.json").write_bytes(b"{}")
            (d / "edges.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                export(d, d, source, d / "new")
            self.assertFalse((d / "new").exists())
            with self.assertRaises(FileExistsError):
                export(d, d, source, d)

    def test_recipe(self):
        recipe = json.loads((HERE / "fallow_recipe.json").read_bytes())
        self.assertEqual(set(recipe["source_lf_sha256"]), {
            "fallow.py", "silt.py", "furrow.py", "vale_plan.py", "vale_ground.py", "vale_edges.py",
            "vale_map_digest.py", "silt_release.json", "fallow_release.json",
        })
        for name, pin in recipe["source_lf_sha256"].items():
            raw = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(sha256(raw).hexdigest(), pin, name)
        release = json.loads((HERE / "fallow_release.json").read_bytes())
        prior = json.loads((HERE / "silt_release.json").read_bytes())
        for k in ("map_sha256", "edge_sha256", "channels", "origin", "pixels_per_m"):
            self.assertEqual(release[k], prior[k])
        for k in ("albedo", "substrate"):
            self.assertNotEqual(release[k]["sha256"], prior[k]["sha256"])
