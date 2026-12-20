"""Run the roof package tests in the directory discovered by validate."""

from pathlib import Path
import subprocess
import sys
import unittest


class RoofExport(unittest.TestCase):
    def test_public_build(self):
        # Court exporters use sibling imports. Isolate their search path.
        subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "test_spall"],
            cwd=Path(__file__).resolve().parent / "court",
            check=True,
        )
