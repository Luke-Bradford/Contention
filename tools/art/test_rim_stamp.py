"""Check the crater fitting header independently of private UE assets."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class RimStamp(unittest.TestCase):
    def test_surface_and_delivery(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_rim'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=120)

    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_grade_fit_and_reset(self):
        source = Path(__file__).parent/'court/test_rim_stamp.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_rim_stamp'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O0',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', source, '-o', program],
                           check=True, timeout=60)
            subprocess.run([program], check=True, timeout=30)
