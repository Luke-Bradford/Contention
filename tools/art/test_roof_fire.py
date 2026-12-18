"""Exercise roof fire, smoke and comparison checks on an asset-free checkout."""
from pathlib import Path
import subprocess
import sys
import unittest


class RoofFire(unittest.TestCase):
    def test_roof_materials(self):
        subprocess.run([sys.executable, '-B', '-m', 'unittest', 'test_flare', 'test_gable', 'test_column'],
                       cwd=Path(__file__).parent/'court', check=True, timeout=180)
