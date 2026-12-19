"""Field layout, planted contacts and the lane on the private Unreal strip."""

import json
from pathlib import Path
import unittest

import ardent_verge
import bough_field
import brew_track
import marl_field as field


class Headland(unittest.TestCase):
    def test_one_imprint_behind_the_runner(self):
        earlier = ardent_verge.Landing.soil()
        self.assertIn(ardent_verge.TREAD, earlier)
        self.assertIn("float stepMark=cos(40.", earlier)
        strip = field.Edge.soil()
        self.assertNotIn(ardent_verge.TREAD, strip)
        self.assertIn("float stepMark=0.;", strip)
        self.assertEqual(strip.count("float grip="), 1)
        self.assertNotIn("padMark", strip)
        self.assertIn("float behind=smoothstep(2.,6.,x)*(1.-smoothstep(10.,23.,x));", strip)
        self.assertIn("float packed=trail*behind*shoes*saturate(.74+grain+.61*bits+.21*warp-.68*Wear.g);", strip)
        self.assertIn("clay*=1.+packed*(1.-2.*grip)*.40*(1.-smoothstep(.047,.106,fwidth(flow.x)));", strip)

    def test_planting(self):
        plots = field.planting()
        self.assertEqual(plots, field.planting())
        trees, scrub, grass = plots
        release = json.loads(Path(__file__).with_name("bough_release.json").read_bytes())
        tris = {row["name"]: row["triangles"] for row in release}
        total = sum(
            tris["SM_" + name] for group in plots for name, *_ in group if not name.startswith("weeds_")
        )
        earlier = [
            *bough_field.margin_trees(),
            *bough_field.scrub(),
            *bough_field.verge(),
            *ardent_verge.fringe(),
        ]
        old = sum(tris["SM_" + name] for name, *_ in earlier if not name.startswith("weeds_"))
        weeds = sum(name.startswith("weeds_") for name, *_ in grass)
        self.assertEqual((len(trees), len(scrub), len(grass) - weeds, weeds), (173, 1566, 13216, 588))
        self.assertEqual((old, total), (7_447_844, 7_255_170))
        self.assertLessEqual(total, old)
        self.assertLessEqual(weeds, sum(name.startswith("weeds_") for name, *_ in earlier))
        for plants, gap in zip(plots, (4.1, 1.15, 0.235)):
            self.assertEqual(list(field.spaced(plants, gap)), plants)
        self.assertTrue(bough_field.is_fall_oak(*trees[0][:3]))
        self.assertEqual(sum(bough_field.is_fall_oak(*p[:3]) for p in trees), 1)
        for rows, clear, gate in ((trees, 6.0, 3.0), (scrub, 4.5, 3.0), (grass, 0.0, 1.7)):
            self.assertTrue(rows)
            for _, x, y, size, _ in rows:
                self.assertGreater(size, 0.0)
                self.assertGreaterEqual(abs(y - field.axis(x)), clear)
                self.assertGreaterEqual(((x + 9.95) / 2.46) ** 2 + ((y + 2.55) / 1.86) ** 2, 1.0)
                if abs(y - field.bank_edge(x)) < 6.0:
                    self.assertGreater(abs(field.gate(x, y)), gate)
        mask = field.Edge(woody=(trees, scrub))
        for _, x, y, *_ in trees:
            self.assertEqual(mask.cover(x, y)[1], 1.0)

    def test_neighbours_across_cell_edges(self):
        points = [("o", x, y, 1.0, 0.0) for x, y in [(0.0, 0.0), (-0.01, -0.01), (-1.01, 0.01), (0.1, 0.999)]]
        self.assertEqual(list(field.spaced(points, 1.0)), [points[0], points[2], points[3]])
        u = bough_field.FALL_OAK[0]
        plants = [("shrub_0", u + 0.1, 0., 1., 0.), ("shrub_1", u, 0., 1., 0.)]
        self.assertEqual(list(field.spaced(plants, 1.0)), plants[:1])
        self.assertFalse(bough_field.is_fall_oak("tree_oak_0", u, 0.))

    def test_grade_and_contacts(self):
        ground = bough_field.Surface(field.surface()[0])
        for plants in field.planting():
            for _, x, y, _, _ in plants:
                self.assertLess(abs(ground.height(x, y)), 16.0)
        for x in range(-3, 4):
            for y in (-1.5, 0.0, 1.5):
                self.assertEqual(field.bed(x, y), brew_track.bed(x, y))
        grass = field.shoulder(ground.points)
        self.assertTrue(0 < len(grass.tri) < 3 * 75000)
        for x, y, z in grass.p[::121]:
            self.assertGreater(z - ground.height(x, y), -0.05)
        self.assertGreater(ground.height(-40.0, -43.0) - ground.height(14.0, 25.0), 8.0)
        for x in range(-70, 71):
            for side in (-1.0, 1.0):
                y = brew_track.wheel(x, side)
                for value in (*field.cover(x, y), field.damp(x, y + 12.0, ground.height(x, y + 12.0))):
                    self.assertTrue(0 <= value <= 1)
        # The packed entrance crosses a former low spot on the same side as the stubble.
        crossing = field.bank_edge(-2.0) + 2.8
        self.assertLess(brew_track.bed(-2.0, crossing), -0.3)
        self.assertGreater(field.bed(-2.0, crossing), 0.0)
        self.assertEqual(field.damp(0.0, -11.0, -3.0), 0.0)
        self.assertGreater(field.damp(14.0, 25.0, -2.72), 0.2)
        # Keep the landing on the same side of the ditch.
        self.assertAlmostEqual(field.bed(-9.95, -2.55), brew_track.bed(-9.95, -2.55))
