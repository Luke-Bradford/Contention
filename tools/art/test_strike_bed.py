"""Check the contact helper and compile the battle observer without private assets."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class Lane(unittest.TestCase):
    def test_shoes_and_grade(self):
        cl = shutil.which("cl") if sys.platform == "win32" else None
        cc = cl or shutil.which("c++")
        if not cc:
            self.skipTest("C++20 compiler required")
        court = Path(__file__).resolve().parent / "court"
        include = str(court.parents[2] / "simcore" / "include")
        with TemporaryDirectory() as tmp:
            exe = str(Path(tmp) / ("check.exe" if sys.platform == "win32" else "check"))
            if cl:
                flags = [cc, "/nologo", "/std:c++20", "/O2", "/EHsc", "/fp:precise"]
                check, build = ["/Zs", "/I" + include], ["/Fe:" + exe]
            else:
                flags = [cc, "-std=c++20", "-O2", "-ffp-contract=off"]
                check, build = ["-fsyntax-only", "-I" + include], ["-o", exe]
            subprocess.run([*flags, *check, court / "strike_take.cpp"], cwd=tmp, check=True)
            subprocess.run([*flags, *build, court / "test_strike_bed.cpp"], cwd=tmp, check=True)
            heights = ["0"] * 513**2
            heights[1], heights[513], heights[514] = "2.0", "4.0", "8.0"
            surface = " ".join(heights)
            result = subprocess.run([exe], cwd=tmp, input=surface, capture_output=True, text=True, check=True)
            a, b, left, right = map(int, result.stdout.split())
            self.assertEqual((a, b), (4, 3))
            self.assertTrue(400 < left < 1100 and 400 < right < 1100)
            for bad in ("0", "nan", surface + " 5"):
                self.assertEqual(subprocess.run([exe], input=bad, cwd=tmp, text=True).returncode, 1)
