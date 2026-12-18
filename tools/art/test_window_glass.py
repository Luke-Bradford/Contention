"""Run the self-contained window flight checks with the Linux CI compiler."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from court.glass_chip import flake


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

    @unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('c++'), 'Linux C++20 test')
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
