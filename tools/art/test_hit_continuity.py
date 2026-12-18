"""Execute the public LTV hit sequence independently of private UE assets."""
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
            subprocess.run([program], check=True, timeout=30)
