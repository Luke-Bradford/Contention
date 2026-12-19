"""Regrowth, traffic and contact on the field strip without Unreal."""

from collections import Counter
import json
from math import cos, radians, sin
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import bough_field
import hay_field as field
import marl_field


class Pasture(unittest.TestCase):
    def test_traffic(self):
        self.assertIs(field.surface, marl_field.surface)
        self.assertIs(field.bed, marl_field.bed)
        for x in range(-46, 47):
            self.assertFalse(field.clear(x, field.axis(x)))
        for direction, radius in ((-1, 7.3), (1, 6.1)):
            for angle in (25, 40, 55, 70, 85):
                for wheel in (-1.09, 1.09):
                    r = radius + wheel
                    x = direction * (radius - r * sin(radians(angle))) - 1.43
                    y = r * cos(radians(angle)) - radius - 0.286745 * x
                    self.assertFalse(field.clear(x, y))
        self.assertTrue(field.clear(23.0, field.axis(23.0) + 4.0))
        self.assertFalse(field.clear(-9.95, -2.55))

    def test_wear(self):
        code = field.Edge.soil()
        # Catch redeclarations across the shared and local custom-node blocks.
        names = re.findall(r"float\d?\s+(\w+)\s*=", code)
        self.assertIn("tyreMask", names)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(
            code.count("Texture2DSample("), marl_field.Edge.soil().count("Texture2DSample(")
        )
        self.assertIn("float stepMark=0.;", code)
        self.assertIn("float trackPrint=0.;", code)

    def test_vegetation(self):
        rows = field.planting()
        self.assertEqual(rows, field.planting())
        trees, scrub, grass = rows
        earlier = marl_field.planting()[0]
        self.assertEqual(trees[: len(earlier)], earlier)
        self.assertTrue(bough_field.is_fall_oak(*trees[0][:3]))
        for name, x, y, _, _ in trees[len(earlier) :]:
            self.assertTrue(name.startswith(("tree_alder_", "tree_birch_")))
            self.assertTrue(-2.17 < field.bed(x, y) < -1.09)
        for layer, gap in zip(rows, (4.1, 1.41, 0.281), strict=True):
            self.assertEqual(layer, list(marl_field.spaced(layer, gap)))
            for _, x, y, scale, _ in layer:
                self.assertGreater(scale, 0.0)
                self.assertTrue(field.clear(x, y))
        self.assertEqual((len(trees), len(scrub), len(grass)), (179, 1619, 11250))
        blades = [p for p in grass if not p[0].startswith("weeds_")]
        self.assertEqual((len(blades), len(grass) - len(blades)), (10_749, 501))
        counts = Counter("SM_" + p[0] for group in (trees, scrub, blades) for p in group)
        release = json.loads(Path(bough_field.__file__).with_name("bough_release.json").read_bytes())
        triangles = {m["name"]: m["triangles"] for m in release}
        self.assertEqual(sum(n * triangles[k] for k, n in counts.items()), 7_193_524)

    def test_obstruction(self):
        tree = ("tree_alder_0", 0.0, field.axis(0.0), 1.0, 0.0)
        shrub = ("shrub_1", *tree[1:])
        with patch.object(marl_field, "planting", return_value=([tree], [], [])):
            with self.assertRaisesRegex(ValueError, "Existing tree"):
                field.planting()
        with (
            patch.object(marl_field, "planting", return_value=([], [], [])),
            patch.object(field, "fringe", return_value=[shrub]),
            patch.object(field, "seep", return_value=[shrub, tree]),
        ):
            self.assertEqual(field.planting(), ([], [], []))

    def test_long_grass(self):
        vertices, _, _ = field.surface()
        surface = bough_field.Surface(vertices)
        mesh = field.shoulder(vertices)
        self.assertEqual(len(mesh.tri), 3 * 139_952)
        self.assertEqual(len(mesh.normals), len(mesh.p))
        # Each tuft has four blades, each made of two triangles.
        for x, y, z in mesh.p[::24]:
            self.assertTrue(field.clear(x, y))
            self.assertAlmostEqual(z, surface.height(x, y) - 0.018)
