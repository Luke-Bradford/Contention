"""One recorded drive. No commandlet, installed content or writable game assets."""

import json
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from alloy_grade import Grade, fringe
from alloy_lane import section
from strike_ground import bend, compression, read, shoulder, verify


def fixture():
    # Minimal records in observer order. verify() separately pins every byte
    # of the real trace, including optional bounce events, for UE imports.
    rows = []
    for i in range(600, 1321):
        if i == 1200:
            rows.append("hash 1200 5138713ac28a86d2")
        rows.append(f"pose {i} 352 775 -90 -90 {int(i < 1216)} {int(i >= 617)}")
        if i == 600:
            rows.extend(("launch 600 108 9 359 941 617", "bounce 600 65 1 1 0 0", "damage 600 1"))
        if i == 617:
            rows.extend(("pierce 617 108 9 1 0 0", "damage 617 3"))
        if i == 618:
            rows.append("damage 618 1")
        if i == 1200:
            rows.extend(("launch 1200 108 9 359 941 1216", "launch 1200 111 9 399 940 1216"))
        if i == 1216:
            rows.extend(("pierce 1216 108 9 1 1 1", "pierce 1216 111 9 1 1 1", "damage 1216 4"))
    return "\n".join(rows)


class Replay(unittest.TestCase):
    def test_same_tick_hits(self):
        states, shots = read(fixture())
        self.assertEqual(states[600].heading, pi / 2)
        self.assertEqual(states[1215].aim, -90)
        self.assertTrue(states[1200].disarmed)
        self.assertFalse(states[1216].alive)
        self.assertEqual(shots[1216, 108, 9], (1200, 359., 941.))
        self.assertEqual(shots[1216, 111, 9], (1200, 399., 940.))

    def test_changed_run(self):
        text = fixture()
        for old, new in (("bounce 600 65 1 1 0 0", "bounce 600 65 1 1 0 1"),
                         ("5138713a", "5139713a"), ("352 775", "nan 775"), ("pose 715", "pose 716"),
                         ("pierce 1216 111", "pierce 1216 108"), ("launch 1200 111", "launch 1201 111"),
                         ("damage 1216 4", "damage 1216 5"), ("damage 617 3", "damage 617 2")):
            with self.subTest(key=old), self.assertRaises(ValueError):
                read(text.replace(old, new))

    def test_bad_pair(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "take.txt").write_text(fixture())
            (path / "mask.rgba").write_bytes(b"changed")
            (path / "Tread.png").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verify(path)


class Relief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[3]
        plan = json.loads((root / "data/maps/brodek_vale/map.json").read_bytes())
        lane, = (k for k in plan["terrain"] if k["id"] == "west_lane" and k["class"] == "track")
        cls.raw = section(lane["line"]).tobytes()

    def test_plants_follow_the_lane_outside_the_wheel_paths(self):
        grade = Grade(self.raw, lambda x, y: 0., contact=lambda x, y: 0.)
        plants = [(2, x, 784., .3, 1., .75) for x in range(362, 388)]
        items = list(shoulder(grade, plants))
        self.assertEqual(items, list(shoulder(grade, plants)))
        self.assertTrue(items)
        for _, x, y, a, width, height in items:
            mm, road, _, _ = grade.node(round(x * 8), round(y * 8))
            self.assertEqual(road, 0)
            self.assertGreaterEqual(mm, -8)
            self.assertTrue(width > 0 and height > 0)
        # No companions for drilled crops or plants in the distant fields.
        self.assertFalse(list(shoulder(grade, [(4, 362., 784., 0., 1., 1.),
                                               (0, 369., 762.5, 0., 1., 1.)])))

    def test_unsupported_belt_brushes_stalks_without_stamping_soil(self):
        mask = bytes((255, 0, 0, 255)) * 1024**2
        for a, dx, dy in [(0., 0., 1.), (pi / 2, -1., 0.)]:
            route = [(360., 780., a)]
            for side in (-1., 1.):
                x, y = 360. + side * 1.49 * dx, 780. + side * 1.49 * dy
                self.assertEqual(compression(mask, x, y), 0.)
                self.assertEqual(bend(mask, route, x, y, .8, False), (1., a))
                self.assertEqual(bend(mask, [], x, y, .8, False), (0., 0.))
            self.assertLess(bend(mask, route, 360., 780., .8, False)[0], .6)
            self.assertEqual(bend(mask, route, 365., 785., .8, False), (0., 0.))

    def test_ground_and_sward_use_the_same_contact(self):
        mask = bytearray((255, 0, 0, 255)) * 1024**2
        # 0.5 m square under one shoe run. Nothing under the old parked tank.
        for j in range(364, 372):
            for i in range(252, 260):
                mask[4 * (i + j * 1024)] = 0
        bare = Grade(self.raw, lambda x, y: 0., contact=lambda x, y: 0.)
        grade = Grade(self.raw, bare.z, contact=lambda x, y: compression(mask, x, y))
        self.assertEqual(grade.contact(352., 775.), 1.)
        self.assertAlmostEqual(grade.height(352., 775.), bare.height(352., 775.) - .026)
        self.assertEqual(grade.height(352., 775.5), bare.height(352., 775.5))
        self.assertEqual(grade.height(376., 791.), bare.height(376., 791.))
        self.assertGreater(len(grade.cells), len(bare.cells))
        self.assertTrue(any(abs(x - 376.) < 4.2 and abs(y - 789.45) < 3.1
                            for _, x, y, *_ in fringe(bare, parked=False)))
