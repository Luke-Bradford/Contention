"""Run the shell smoke simulation and delivery tests without private assets or Blender."""
from pathlib import Path
import subprocess
import sys
import unittest


class Smoke(unittest.TestCase):
    def test_shell_plume(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_billow'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=180)
