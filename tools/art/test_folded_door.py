"""Exercise the panel mapping and bent-door wear generator without private assets."""
from pathlib import Path
import subprocess
import sys
import unittest


class BentDoor(unittest.TestCase):
    def test_bent_steel(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_crease', 'test_plate_geometry', 'test_door_geometry'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=180)
