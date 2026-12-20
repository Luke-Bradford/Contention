"""Run the roof package tests in the directory discovered by validate."""

from pathlib import Path
import subprocess
import sys
import unittest


class RoofExport(unittest.TestCase):
    def test_public_build(self):
        # Court exporters use sibling imports. Isolate their search path.
        folder = Path(__file__).resolve().parent / "court"
        self.assertTrue((folder / "test_spall.py").is_file())
        run = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(folder), "-p", "test_spall.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertNotIn("Ran 0 tests", run.stdout)
