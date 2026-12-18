"""Run the self-contained window flight checks with a C++20 compiler."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

from court.glass_chip import flake
from court.glass_sound import RATE, bake


class WindowGlass(unittest.TestCase):
    def test_closed_fragment_and_support_box(self):
        vertices, faces = flake()
        p = np.array(vertices)*100.
        np.testing.assert_allclose(p.max(0), [5., 5., .5])
        np.testing.assert_allclose(p.min(0), [-5., -5., -.5])
        self.assertEqual(len(faces), 20)
        edges = [(a, b) for f in faces for a, b in zip(f, f[1:]+f[:1])]
        self.assertEqual(len(set(edges)), len(edges))
        self.assertEqual(set(edges), {(b, a) for a, b in edges})
        for a, b, c in p[faces]:
            self.assertGreater(np.cross(b-a, c-a)@a, 0.)

    def test_two_separate_one_shots(self):
        with tempfile.TemporaryDirectory() as folder:
            bake(Path(folder))
            with self.assertRaises(FileExistsError):
                bake(Path(folder))
            takes = set()
            for cue, peak in [('crack', .63), ('scatter', .25)]:
                for i in range(3):
                    with wave.open(str(Path(folder)/f'{cue}_{i}.wav'), 'rb') as wav:
                        self.assertEqual(wav.getparams()[:3], (1, 2, RATE))
                        data = wav.readframes(wav.getnframes())
                    samples = np.frombuffer(data, '<i2')/32767.
                    self.assertLess(np.flatnonzero(abs(samples)>.01)[0], 10)
                    self.assertAlmostEqual(abs(samples).max(), peak, places=4)
                    self.assertEqual(samples[0], 0.)
                    self.assertEqual(samples[-1], 0.)
                    takes.add(data)
            self.assertEqual(len(takes), 6)

    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_flight(self):
        source = Path(__file__).parent/'court/test_window_glass.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_window_glass'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', source, '-o', program],
                           check=True, timeout=60)
            subprocess.run([program], check=True, timeout=30)
            trace = subprocess.check_output([program, '--trace'], timeout=30)
            samples = np.loadtxt(trace.splitlines())
        self.assertEqual(samples.shape, (8*7*32, 18))
        self.assertTrue(np.isfinite(samples).all())
        self.assertTrue((samples[:, -3:] > 0).all())
        np.testing.assert_array_equal(samples[:, :3], list(np.ndindex(8, 7, 32)))
        rest = samples.reshape(8, 7, 32, 18)[:, -1]
        np.testing.assert_allclose(rest[:, :, 5], rest[:, :, -1]*.5, atol=.0001)
