"""Include the vehicle ignition checks in art validation."""
from pathlib import Path
import subprocess
import sys
import unittest


class BrewVolume(unittest.TestCase):
    def test_volume(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_brew'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=120)
