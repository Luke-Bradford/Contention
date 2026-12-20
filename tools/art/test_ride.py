"""Exercise the header and the exact trace reader in the art suite collected by validate."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

COURT = Path(__file__).resolve().parent / "court"


class Ride(unittest.TestCase):
    def test_motion(self):
        cl = shutil.which("cl") if sys.platform == "win32" else None
        cc = cl or shutil.which("c++")
        if not cc:
            self.skipTest("C++20 compiler required")
        with TemporaryDirectory() as tmp:

            def build(name):
                exe = str(Path(tmp) / (name + (".exe" if sys.platform == "win32" else "")))
                source = str(COURT / (name + ".cpp"))
                if cl:
                    flags = ["/nologo", "/std:c++20", "/O2", "/MD", "/EHsc", "/fp:precise"]
                    if name == "test_ride":
                        flags.append("/DNDEBUG")
                    cmd = [cc, *flags, source, "/Fe:" + exe]
                else:
                    flags = ["-std=c++20", "-O2", "-fno-fast-math", "-ffp-contract=off"]
                    if name == "test_ride":
                        flags.append("-DNDEBUG")
                    cmd = [cc, *flags, source, "-o", exe]
                subprocess.run(cmd, cwd=tmp, check=True)
                return exe

            subprocess.run([build("test_ride")], cwd=tmp, check=True)
            trace = build("ride_trace")
            grid = "7 " * (41 * 41)
            rows = "".join(f"{i} {360 + min(i - 100, 1)} 766 0 1\n" for i in range(100, 601))
            proc = subprocess.run([trace], input=grid + rows, capture_output=True, text=True, check=True)
            data = proc.stdout.splitlines()
            self.assertEqual(len(data), 501)
            self.assertEqual(len(data[-1].split()), 692)
            for value, expected in zip(data[0].split()[:4], (100, 7, 0, 0), strict=True):
                self.assertAlmostEqual(float(value), expected)
            self.assertNotEqual(data[0].split()[4:], data[1].split()[4:])
            self.assertEqual(data[1].split()[4:], data[-1].split()[4:])
            bad = subprocess.run(
                [trace], input=grid + rows.replace("101 ", "100 ", 1), capture_output=True, text=True
            )
            self.assertEqual(bad.returncode, 2)
