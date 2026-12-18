"""Exercise the art-only C++ solver even on an asset-free checkout."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class PanelLanding(unittest.TestCase):
    def test_material_bindings(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_clatter'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=30)

    @unittest.skipUnless(sys.platform in ('linux', 'darwin') and shutil.which('c++'), 'C++20 test on Linux or macOS')
    def test_contact_and_replay(self):
        source = Path(__file__).parent/'court/test_door_flight.cpp'
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder)/'test_door_flight'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O0', '-DNDEBUG',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-fno-omit-frame-pointer', source, '-o', program],
                           check=True, timeout=60)
            subprocess.run([program], check=True, timeout=30)
