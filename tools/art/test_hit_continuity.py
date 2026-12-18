"""Execute the public LTV hit sequence independently of private UE assets."""
from math import isclose
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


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
        from court.vent_profile import curve, profile
        controls = [list(map(float, line.split())) for line in data.splitlines()]
        self.assertEqual(len(controls), 4)
        args = ((0., 102., 140.), (0., 1., 0.), (600., 0., 0.), (60., -40., 0.))
        for t, row in zip((.1, .75, 2., 3.), controls):
            self.assertEqual(len(row), 21)
            position, _, values = profile(*args, t)
            for actual, expected in zip(row[:4]+row[13:], [t, *position, *values[9:]]):
                self.assertTrue(isclose(actual, expected, abs_tol=.00002, rel_tol=1.e-6))
            # Decode like M_Vent. Compare each coordinate to the unrounded
            # analytic position within half a bin plus 1 micron for input floats.
            _, _, size, axes, _, _ = curve(*args, t)
            for i, packed in enumerate(row[4:13]):
                self.assertTrue(packed.is_integer() and 0 <= packed < 2048**2)
                axis = axes[i % 3]
                step = size[i % 3]/2047.
                mid = (min(axis)+max(axis))*.5
                high, low = divmod(int(packed), 2048)
                for j, code in enumerate((low, high)):
                    error_cm = mid+(code-1023.5)*step-axis[2*(i//3)+j]
                    self.assertLessEqual(abs(error_cm), .5*step+.0001)
