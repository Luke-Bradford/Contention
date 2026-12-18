"""Exercise the art-only C++ solver even on an asset-free checkout."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Spill(unittest.TestCase):
    def test_material_bindings(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_spill_binding'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=30)

    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_flow_and_replay(self):
        source = Path(__file__).parent/'court/test_spill.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_spill'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O0', '-DNDEBUG',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', source, '-o', program],
                           check=True, timeout=60)
            subprocess.run([program], check=True, timeout=30)
            text = '63 391 '+'0 '*841+'6.5 1 0 0.4 -0.2'
            rows = subprocess.run([program, '--fixture'], input=text, capture_output=True, text=True,
                                  check=True, timeout=30).stdout.splitlines()
            self.assertEqual(len(rows), 3)
            pixels = bytes(map(int, rows[1].split()))
            self.assertEqual(len(pixels), 128*128*4)
            self.assertEqual(pixels[(56*128+56)*4], 255)
            controls = list(map(float, rows[2].split()))
            self.assertEqual(len(controls), 9)
            self.assertEqual(controls[:5], [63., 0., 6.25, 1., 0.])
            self.assertEqual(controls[6:8], [.4, -.2])
