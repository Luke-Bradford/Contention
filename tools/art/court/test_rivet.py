"""Shot timing, pose conventions and contact to PCM, without private media."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

import rivet_bake
import rivet_clock as clock
import rivet_encode as film
from rivet_grass import loading, sweep
from rivet_shader import COAT


class Replay(unittest.TestCase):
    def test_orientation(self):
        for angles in ((0, 0, 0), (-3.8269, -3.27, .52), (-180, 18, 43)):
            matrix = np.array(rivet_bake.basis(*angles)).reshape((3, 3))
            np.testing.assert_allclose(matrix @ matrix.T, np.eye(3), atol=1.e-8)
            self.assertAlmostEqual(np.linalg.det(matrix), 1.)
        self.assertAlmostEqual(rivet_bake.basis(-90, 0, 0)[1], -1.)

    def test_projectiles_stop_on_the_first_contact(self):
        self.assertEqual(clock.tick(0), -96)
        self.assertEqual(clock.tick(24), 0)
        self.assertEqual(clock.tick(42), 72)
        self.assertGreater(clock.tick(91), 258)
        start, end = (431., -15240., 35.), (0., -188., 118.)
        for frame in range(clock.FRAMES):
            step = clock.tick(frame)
            pieces = list(clock.streak(start, end, step))
            if step >= 0 or frame == 0:
                self.assertFalse(pieces)
                continue
            nose = np.array(end) + (np.array(end)-start)*(step/96)
            for i, (point, axes, scale, _) in enumerate(pieces):
                self.assertAlmostEqual(np.linalg.det(axes), 1.)
                front = point + np.array(axes[0])*scale[0]*50
                if i == 0:
                    np.testing.assert_allclose(front, nose, atol=1.e-8)
                self.assertLessEqual((front-nose) @ axes[0], 1.e-7)
        with self.assertRaises(ValueError):
            clock.tick(120)
        with self.assertRaises(ValueError):
            list(clock.streak(start, start, -1))

    def test_stems_only_settle_under_the_sheet(self):
        axes = (1., 0., 0., 0., 1., 0., 0., 0., 1.)
        path = list(sweep({i: (0., 0., z, *axes) for i, z in enumerate((90., 40., 18., 70.))}))
        curve = loading(path, (0., 0., 0.), 30., 34.)
        self.assertEqual(list(curve), [1, 2])
        self.assertLess(curve[1], curve[2])
        self.assertEqual(curve[2], 1.)
        self.assertFalse(loading(path, (102., 0., 0.), 30., 34.))
        self.assertFalse(loading(path, (0., 0., -72.), 30., 34.))
        self.assertFalse(loading(path, (0., 0., 0.), 0., 0.))

    def test_physical_contacts(self):
        frames = {i: [0.]*36+[force, -85., 0., 0.] for i, force in
                  [(0, 0), (70, 324), (71, 283), (120, 132), (133, 75), (211, 112)]}
        self.assertEqual([t for t, *_ in clock.contacts(frames)], [70, 120, 211])
        # Synthetic impulses begin 17 samples into each mono recording.
        tone = np.zeros(100)
        tone[17] = .75
        cuts = {film.MOTOR: np.zeros(4*film.RATE), film.BEDS['air']: np.zeros(4*film.RATE),
                film.WEIGHT: tone, '802/wav/hit_pen/pen_1': tone}
        for name in ('metal_b_2', 'metal_a_0', 'metal_a_1', 'metal_a_2'):
            cuts["802/wav/impact_metal/"+name] = tone
        sound = film.mix(cuts, 40, frames)
        self.assertEqual(sound.shape, (192000, 2))
        for t in (0, 70, 120, 211):
            sample = (t+96)*400
            self.assertTrue((sound[sample] > 0).all())
            self.assertFalse(sound[sample-1].any())
        self.assertFalse(sound[(71+96)*400].any())
        self.assertLess(abs(film.mix(cuts, 150, frames)).max(), abs(sound).max())

    def test_publish_pair(self):
        def fail(_root, _src, stage, _work, _ffmpeg):
            stage.mkdir()
            (stage / "first").touch()
            raise RuntimeError("Interrupted")

        def finish(_root, _src, stage, _work, _ffmpeg):
            stage.mkdir()
            for name in ("first", "second"):
                (stage / name).touch()

        with TemporaryDirectory() as folder:
            target = Path(folder) / "review"
            with patch.object(film, "render_pair", fail), self.assertRaisesRegex(RuntimeError, "Interrupted"):
                film.encode(None, None, target, None, None)
            self.assertFalse(target.exists())
            with patch.object(film, "render_pair", finish):
                film.encode(None, None, target, None, None)
            with self.assertRaises(FileExistsError):
                film.encode(None, None, target, None, None)
            self.assertEqual(sorted(p.name for p in target.iterdir()), ["first", "second"])

    def test_bad_private_take(self):
        with self.assertRaisesRegex(ValueError, "Recheck"):
            rivet_bake.read("wrong order")

    def test_two_hits(self):
        pose = ' '.join(map(str, [0.]*40))
        paint = [0.]*32
        paint[3] = paint[11] = 12
        rows = ["hit 3 0 0 0 0 0 0", "hit -1 0 0 0 0 0 0",
                "paint "+" ".join(map(str, paint)), "plate 0 2 0 0 0 0", "frame 0 "+pose,
                "spark 0 "+"0 "*19, "spark 0 "+"0 "*19, "rest 0"]

        def read(lines):
            data = "\n".join(lines)
            with patch.object(rivet_bake, 'DIGEST', sha256(data.encode()).hexdigest()):
                return rivet_bake.read(data)

        self.assertEqual(len(read(rows)[5]), 2)
        with self.assertRaises(ValueError):
            read([rows[0], *rows[2:]])
        with self.assertRaises(ValueError):
            read([rows[1], rows[0], *rows[2:]])
        with self.assertRaises(ValueError):
            read([*rows[:-1], "rest 9"])
        with self.assertRaises(ValueError):
            read([*rows, "soil 0 1 2"])
        with self.assertRaises(ValueError):
            read([*rows, "spark 1 "+"0 "*19])
        with self.assertRaises(ValueError):
            read(rows[:5] + rows[-1:])

    def test_layer(self):
        self.assertNotIn("Texture2D", COAT)
        self.assertIn("if (hole.w<=0.) continue;", COAT)
        self.assertIn("if (plume<=0.) return Original;", COAT)
        for hit in range(4):
            self.assertIn("Scar"+str(hit), COAT)
            self.assertIn("Axis"+str(hit), COAT)
