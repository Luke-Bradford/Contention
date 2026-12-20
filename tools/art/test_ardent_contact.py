"""Exercise the public Ardent contact test in the existing art validation job."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class ArdentContact(unittest.TestCase):
    def test_from_public_tables(self):
        court = Path(__file__).resolve().parent / "court"
        msvc = shutil.which("cl.exe") if os.name == "nt" else None
        compiler = msvc or shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            if sys.platform == "linux" and os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("Expected a C++20 compiler on the Linux art runner")
            self.skipTest("Run with a C++20 compiler on PATH")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tables = root / "tables"
            subprocess.run([sys.executable, "-B", court/"ardent_export.py", "--tables", tables],
                           check=True, cwd=root)
            source = court / "test_ardent_sides.cpp"
            test = root / ("contact.exe" if os.name == "nt" else "contact")
            if msvc:
                args = [compiler, "/nologo", "/EHsc", "/std:c++20", f"/I{tables}", f"/I{court}", f"/Fe{test}", source]
            else:
                args = [compiler, "-std=c++20", "-I", tables, "-I", court, "-o", test, source]
            subprocess.run(args, check=True, cwd=root)
            result = subprocess.run([test, tables/"plate.raw"], cwd=root, check=True, stdout=subprocess.PIPE)
            self.assertIn(b"14 synthetic positions passed", result.stdout)

            # Exercise the private trace reader's toolchain without private input.
            trace = root / ("throw.exe" if msvc else "throw")
            build = [compiler, "/nologo", "/EHsc", "/std:c++20", f"/Fe{trace}"] if msvc else [
                compiler, "-std=c++20", "-o", trace]
            subprocess.run([*build, court/"keel_trace.cpp"], check=True, cwd=root)
            self.assertEqual(subprocess.run([trace], cwd=root).returncode, 1)

            kit = root / "spur"
            subprocess.run([sys.executable, "-B", court/"spur_export.py", "--tables", kit],
                           check=True, cwd=root)
            flags = ["/DCOURT_SPUR", f"/I{kit}"] if msvc else ["-DCOURT_SPUR", "-I", kit]
            subprocess.run([compiler, *flags, *args[1:]], check=True, cwd=root)
            result = subprocess.run([test, kit], cwd=root, check=True, stdout=subprocess.PIPE)
            self.assertIn(b"14 synthetic positions passed", result.stdout)
