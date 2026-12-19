"""Run without Blender, private assets, the engine or a GPU."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from ardent_export import tables
from ardent_panel import shapes
from ardent_take import Take
import ardent_verge
from bough_field import Footprints
from brew_track import axis
import brew_sound


class Release(unittest.TestCase):
    def test_pinned_geometry(self):
        release = json.loads(Path(__file__).with_name("ardent_damage.json").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"contact"
            tables(folder)
            for name in ("plate.raw", "ardent_shape.h"):
                self.assertEqual(sha256((folder/name).read_bytes()).hexdigest(), release[name])
            with self.assertRaises(FileExistsError):
                tables(folder)
        counts = {}
        for name, mesh in shapes():
            self.assertEqual(len(mesh.rgb), len(mesh.p))
            self.assertTrue(np.all(np.isfinite(mesh.p)))
            self.assertLess(max(mesh.tri), len(mesh.p))
            self.assertGreaterEqual(min(mesh.tri), 0)
            counts[name] = len(mesh.tri)//3
        self.assertEqual(counts, dict(Rail=6008, Rack=8216, Plate=664))

    def test_woodland_contact(self):
        extra = list(ardent_verge.fringe())
        ground = ardent_verge.Landing(fringe=extra)
        self.assertGreater(len(extra), 0)
        for name, x, y, size, _ in extra:
            self.assertGreater(abs(y-axis(x)), 5.)
            self.assertGreater(size, 0.)
            self.assertEqual(ground.cover(x, y)[int(name.startswith("tree_"))], 1.)
        self.assertIn("Slide", ground.soil())
        self.assertNotIn("Slide", Footprints.soil())


class Clip(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        pose = [0, 0, 120, 1, 0, 0, 0, 1, 0, 0, 0, 1]
        self.rows = [[4, 10, 30, 120]]
        for i in range(14):
            self.rows.append(pose+[.1, 2 if i == 4 else 0, 3, 4, 0, .1])
        for tick in range(620):
            c = min(tick, 180)
            kick = 310 if tick in (71, 74, 90) else 0
            self.rows.append([c]+pose[1:]+[kick, 125, 50, 0]+[c*.2]+pose[1:]+[c*.1]+pose[1:])

    def read(self):
        (self.directory/"flight.txt").write_text("\n".join(" ".join(map(str, row)) for row in self.rows))
        return Take(self.directory)

    def test_replay(self):
        take = self.read()
        before = list(take.plates(24))
        self.assertEqual(before[4][1][1:4], [0, 0, 0])
        self.assertEqual(list(take.plates(25))[4][1][1:4], [2, 3, 4])
        after = list(take.plates(30))
        self.assertEqual([after[i][0][0] for i in range(2, 7)], [0, 4, 20, 2, 0])
        self.assertEqual(list(take.plates(179))[4][0][0], 180)
        self.assertEqual(list(take.plates(24)), before)
        self.assertEqual([hit[0] for hit in take.impacts], [71, 90])

    def test_invalid(self):
        for i, j, value in ((0, 0, 14), (5, 13, 1), (2, 2, float("nan")),
                            (15, 1, 11), (122, 19, -1), (-1, 2, 12)):
            with self.subTest(row=i, slot=j):
                old = self.rows[i][j]
                self.rows[i][j] = value
                with self.assertRaises(ValueError):
                    self.read()
                self.rows[i][j] = old
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.read()

    def test_cue_sample(self):
        cuts = defaultdict(lambda: np.zeros(brew_sound.N))
        cuts["802/wav/impact_metal/metal_b_2"][620] = .47
        with patch.object(brew_sound, "cue_start", return_value=620):
            before = brew_sound.mix(cuts, 40, 98)
            after = brew_sound.mix(cuts, 40, 98, self.read())
        self.assertEqual(np.flatnonzero(np.any(before != after, axis=1))[0],
                         round((25/30+71/120)*brew_sound.RATE))
