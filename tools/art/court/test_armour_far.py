"""A parked or moving vehicle should have the same missing geometry on either side of a zoom."""

from collections import Counter
import json
from unittest import TestCase

import numpy as np

import armour_far as far


class Distance(TestCase):
    def test_every_seam_once(self):
        pieces = far.plan(10780)
        self.assertEqual(pieces["closed"], set(range(10780)))
        self.assertEqual(pieces["open"], pieces["closed"] - pieces["rear"])
        for frame in [0, 54, 55, 81, 82, 83, 84, 167]:
            seen = Counter()
            for name in far.visible(frame):
                seen.update(pieces[name])
            self.assertEqual(seen, Counter(range(10780)))
        self.assertEqual(far.visible(55), {"open", "rear"})
        self.assertEqual(far.visible(82), {"bare", *far.RELEASE})

    def test_same_bind_and_triangle_counts(self):
        data = json.loads((far.HERE / "armour_far.json").read_bytes())
        original = json.loads((far.HERE / "armour_parts.json").read_bytes())
        self.assertEqual(data["source"], original["source"])
        self.assertIs(data["presentation_only"], True)
        self.assertEqual(set(data["parts"]), set(far.STATES))
        for key, group in far.STATES.items():
            row = data["parts"][key]
            self.assertEqual(row["bind"], original["parts"][group[0]]["bind"])
            self.assertEqual(row["slots"], [far.MATERIAL])
            self.assertEqual(
                row["triangles"],
                sum(original["parts"][item]["triangles"] for item in group),
            )
            for k in ("sha256", "meta"):
                self.assertRegex(row[k], "^[a-f0-9]{64}$")

    def test_staining_stays_local(self):
        rgb = far.scorch(
            np.array([[1.42, -1.69, 1.48], [1.42, 1.69, 1.48], [-2, -1.69, 1.48]])
        )
        self.assertTrue((rgb[0] < 0.1).all())
        self.assertTrue((rgb[0] > 0).all())
        np.testing.assert_equal(rgb[1:], np.ones((2, 3)))
