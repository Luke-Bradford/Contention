"""Check the debris fitting header independently of private UE assets."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Landing(unittest.TestCase):
    def test_surface_and_delivery(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_landing_grade'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=120)

    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_grade_fit_and_reset(self):
        source = Path(__file__).parent/'court/test_landing.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_landing'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O0', '-DNDEBUG',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', source, '-o', program],
                           check=True, timeout=60)
            subprocess.run([program], check=True, timeout=30)
