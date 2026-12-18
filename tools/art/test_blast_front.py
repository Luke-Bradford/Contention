"""Run the directional tank blast checks on the public source tree."""
from pathlib import Path
import subprocess
import sys
import unittest


class BlastFront(unittest.TestCase):
    def test_dust(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_front'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=120)
