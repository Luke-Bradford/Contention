"""Execute the public LTV hit sequence independently of private UE assets."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from court.vent_profile import profile


class HitContinuity(unittest.TestCase):
    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_from_first_hit_to_settled_door(self):
        source = Path(__file__).parent/'court/test_hit_continuity.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_hit_continuity'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O0',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', source, '-o', program],
                           check=True, timeout=60)
            data = subprocess.check_output([program], timeout=30)
        controls = np.loadtxt(data.splitlines())
        self.assertEqual(controls.shape, (4, 21))
        for t, row in zip((.1, .75, 2., 3.), controls):
            position, _, values = profile((0., 102., 140.), (0., 1., 0.), (600., 0., 0.), (60., -40., 0.), t)
            np.testing.assert_array_equal(row[4:13], values[:9])
            np.testing.assert_allclose(row, [t, *position, *values], atol=.00002, rtol=1.e-6)
