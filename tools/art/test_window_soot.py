"""Run the camera and mask checks on an asset-free checkout."""
from pathlib import Path
import subprocess
import sys
import unittest


class WindowSoot(unittest.TestCase):
    def test_openings_and_wall_damage(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_lintel', 'test_hearth', 'test_ruin_burn'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=60)
