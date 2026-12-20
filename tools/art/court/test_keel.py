"""The throw and its pressure, soil, camera and sound cues share one time base."""

from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from bough_field import Surface
import brew_sound
from keel_clearance import gaps, mesh_points
from keel_field import Edge
from keel_table import supports
from keel_take import Landing


def trace(bad_tick=None):
    rows = []
    for i in range(1201):
        contact = {524: 500, 526: 40, 582: 93}.get(i, 0)
        rows.append(" ".join(map(str, (i, 1., 2., float(i == bad_tick),
                                        0, 1, 0, -1, 0, 0, 0, 0, 1,
                                        contact, -975, 36, 0, 80, -40, -300))))
    return SimpleNamespace(read_text=lambda: "\n".join(rows))


class TurretContact(unittest.TestCase):
    def test_tables(self):
        box = np.asarray([(x, y, z) for x in (-98, 98) for y in (-120, 120) for z in (-1, 130)])
        cloud = np.vstack((box, [1, 585, 38]))
        np.testing.assert_equal(cloud, supports(cloud))
        with self.assertRaises(ValueError):
            supports(np.zeros((3, 3)))

    def test_contacts(self):
        flight = Landing(trace())
        p, angles = flight.pose(1.)
        self.assertEqual(p, [1., 2., 0.])
        self.assertEqual(angles, (90., 0., 0.))
        self.assertEqual([r[0] for r in flight.impacts], [524, 582])
        shader = Edge(woody=([], []), landing=flight).soil()
        self.assertNotIn("8.851", shader)
        self.assertIn("Slide-2.18333333", shader)
        self.assertIn("Slide-2.42500000", shader)
        with self.assertRaises(ValueError):
            Landing(trace(1198))

    def test_bad_pose(self):
        with self.assertRaises(ValueError):
            Landing(trace()).pose(-.01)
        with self.assertRaises(ValueError):
            Landing(trace()).pose(5.01)
        raw = trace().read_text().replace("0 1 0 -1 0 0", "0 1 0 1 0 0", 1)
        with self.assertRaises(ValueError):
            Landing(SimpleNamespace(read_text=lambda: raw))

    def test_mesh_origin(self):
        file = SimpleNamespace(read_bytes=lambda: b'{"hull":[[0,0,4]], "top":[[1,2,3],[[5,6,7]]], "rack":[[],[[1,1,1]]]}')
        row = Landing(trace()).rows[0]
        row[1:4] = [2, -1, 1]
        np.testing.assert_equal(mesh_points(file, row), [[5, 6, 7], [2, 3, 4]])
        # Yaw with a tilt. Rotating (1, 2, 3) gives (.76, .68, 3.6).
        row[4:13] = [.6, .8, 0, -.64, .48, .6, .48, -.36, .8]
        row[1:4] = [-.76, -.68, .4]
        np.testing.assert_equal(mesh_points(file, row), [[5, 6, 7], [2, 3, 4]])
        row[4:13] = np.array(row[4:13]).reshape(3, 3).T.ravel().tolist()
        with self.assertRaisesRegex(ValueError, "origin"):
            mesh_points(file, row)
        row[1:4] = [0, 0, 4]
        with self.assertRaisesRegex(ValueError, "origin"):
            mesh_points(file, row)

    def test_skew_strip(self):
        strip = Surface([(0, 0, 2), (20, 3, 1), (0, 30, 6), (20, 33, -9)])
        rows = Landing(trace()).rows
        for x, y in ((3, 4), (12, 29)):
            point = [[y-2, 1-x, 7]]
            gap, = gaps(strip, np.asarray(point), rows[:1])
            self.assertAlmostEqual(gap, 70. - 1000*strip.height(.01*x, .01*y))

    def test_layout_and_material(self):
        import hay_field
        import keel_field
        import keel_skin

        trees, shrubs, grass = keel_field.planting()
        self.assertEqual([len(trees), len(shrubs), len(grass)], [185, 1748, 11250])
        self.assertTrue(all(hay_field.clear(x, y) for _, x, y, *_ in trees+shrubs+grass))
        self.assertIn("float3 patina", keel_skin.FITTINGS)
        self.assertIn("float hole", keel_skin.FITTINGS)

    def test_audio_inputs(self):
        self.assertEqual(brew_sound.inputs("92"), (92, None, None))
        self.assertEqual(brew_sound.inputs("92", "dir"), (92, Path("dir"), None))
        self.assertEqual(brew_sound.inputs("solved", "dir", "file"), (None, Path("dir"), Path("file")))
        with self.assertRaisesRegex(ValueError, "turret trace file"):
            brew_sound.inputs("solved", "dir")
        with self.assertRaisesRegex(ValueError, "fixed contact"):
            brew_sound.inputs("92", "dir", "file")
        with self.assertRaisesRegex(ValueError, "impacts"):
            brew_sound.mix({}, 40, None, turret=SimpleNamespace(impacts=[]))
        with self.assertRaisesRegex(ValueError, "impacts"):
            brew_sound.mix({}, 40, 92, turret=Landing(trace()))
        for bad_frame in (None, 89, 115):
            with self.assertRaisesRegex(ValueError, "frame"):
                brew_sound.mix({}, 40, bad_frame)

    def test_audio(self):
        flight = Landing(trace())
        # Attenuate both ground contacts while preserving motor, strike, air and fire.
        cuts = {name: np.asarray([.03, .4, .3]) for name in
                (brew_sound.WEIGHT, brew_sound.DEBRIS, "802/wav/impact_metal/metal_a_2",
                 "802/wav/impact_metal/metal_b_2", "802/wav/hit_pen/pen_1",
                 "802/wav/blast_small/mid/single/small_0")}
        for name in (brew_sound.BEDS["air"], brew_sound.MOTOR):
            cuts[name] = np.zeros(brew_sound.N)
        low = dict(cuts)
        for name in ("802/wav/impact_metal/metal_b_2", "802/wav/blast_small/mid/single/small_0"):
            low[name] = .25 * cuts[name]
        quiet = brew_sound.mix(low, 40, None, turret=flight)
        mix = brew_sound.mix(cuts, 40, None, turret=flight)
        for tick in (524, 582):
            start = round((1 + tick/240) * brew_sound.RATE)
            self.assertTrue(np.any(mix[start] != quiet[start]))
            np.testing.assert_equal(mix[start-3], quiet[start-3])
