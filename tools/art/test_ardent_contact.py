"""Exercise the public Ardent contact test in the existing art validation job."""

import os
from pathlib import Path
import shutil
import struct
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

            kit = root / "Spur916Kit"
            subprocess.run([sys.executable, "-B", court/"spur_export.py", "--tables", kit],
                           check=True, cwd=root)
            flags = ["/DCOURT_SPUR", f"/I{kit}"] if msvc else ["-DCOURT_SPUR", "-I", kit]
            subprocess.run([compiler, *flags, *args[1:]], check=True, cwd=root)
            result = subprocess.run([test, kit], cwd=root, check=True, stdout=subprocess.PIPE)
            self.assertIn(b"14 synthetic positions passed", result.stdout)
            self.replay(root, court, tables, kit, compiler, msvc)

    def replay(self, root, court, tables, kit, compiler, msvc):
        # A stationary flat carrier under the real generated side panels, with both
        # hits retained on the unburned hull. No proprietary mesh tables.
        (tables / "patina_map.h").write_text("""
#include "tank_scars.h"
namespace CourtDoor::Steel::Scars {
inline constexpr Run panel[] = {{2, 1}};
inline const Bank adc = [] {
    Bank b{};
    b.runs[0][0] = panel;
    return b;
}();
}
""", encoding="ascii")
        mesh = root / "Steel907" / "Mesh"
        mesh.mkdir(parents=True)
        plane = struct.pack("<II12f6I", 4, 6, -400,-175,0, 400,-175,0, 400,-175,300,
                            -400,-175,300, 0,1,2, 0,2,3)
        for part in ("Hull", "Turret", "Gun"):
            (mesh / ("adc_mbt_"+part+".raw")).write_bytes(plane)
        exe = root / ("replay.exe" if msvc else "replay")
        flags = ["/nologo", "/EHsc", "/std:c++20", f"/I{kit}", f"/I{tables}", f"/I{court}", f"/Fe{exe}"] if msvc else [
            "-std=c++20", "-I", kit, "-I", tables, "-I", court, "-o", exe]
        subprocess.run([compiler, *flags, court/"rivet_take.cpp"], check=True, cwd=root)
        motion = "1 0 0 0 1 0 0 0 1 -80 -15000 118 -15 -198 118 90 -15000 118 33 -180 118 "
        trace = subprocess.run([exe], cwd=tables, input=motion + "0 " * (177*177) + "1100 1100",
                               text=True, capture_output=True, check=True)
        lines = trace.stdout.splitlines()
        self.assertTrue(lines[0].startswith("hit 3 "))
        self.assertTrue(lines[1].startswith("hit -1 "))
        self.assertEqual([float(lines[2].split()[k]) for k in (4, 12)], [12., 12.])
        self.assertTrue(any(row.startswith("soil ") for row in lines))
        self.assertTrue(lines[-1].startswith("rest "))
        self.assertEqual(subprocess.run([exe], cwd=tables, input=motion, text=True,
                                        capture_output=True).returncode, 7)
