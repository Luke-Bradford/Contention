"""Check the rendered axis at the actual Run 13 lips using the art-only C++ helper."""

from itertools import product
from math import asin, atan2, degrees, dist
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from court.muzzle import DAMAGED, barrel

COURT = Path(__file__).resolve().parent / "court"


class GunMount(unittest.TestCase):
    def test_aim_and_loss(self):
        cl = shutil.which("cl") if sys.platform == "win32" else None
        cc = cl or shutil.which("c++")
        if not cc:
            self.skipTest("C++20 compiler required")
        inputs = []
        cases = list(product(DAMAGED, (False, True), range(-8, 19), (0, 1), (0, 0.12, 0.24, 0.36, 0.48, 30)))
        for unit, stopped, pitch, lost, age in cases:
            a, b = barrel(unit, stopped, 0.0)
            delta = [y - x for x, y in zip(a, b)]
            inputs.append(" ".join(map(str, [*delta, pitch, lost, age])))
        with TemporaryDirectory() as tmp:
            source = str(COURT / "test_gun_mount.cpp")
            exe = str(Path(tmp) / ("gun.exe" if sys.platform == "win32" else "gun"))
            if cl:
                flags = ["/nologo", "/std:c++20", "/O2", "/MD", "/EHsc", "/fp:precise", "/DNDEBUG"]
                cmd = [cl, *flags, source, "/Fe:" + exe]
            else:
                flags = ["-std=c++20", "-O2", "-fno-fast-math", "-ffp-contract=off", "-DNDEBUG"]
                cmd = [cc, *flags, source, "-o", exe]
            include = str(COURT.parents[2] / "simcore" / "include")
            take = str(COURT / "gun_take.cpp")
            check = ["/Zs", "/I" + include] if cl else ["-fsyntax-only", "-I" + include]
            subprocess.run([cc, *flags, *check, take], cwd=tmp, check=True)
            subprocess.run(cmd, cwd=tmp, check=True)
            proc = subprocess.run([exe], cwd=tmp, input="\n".join(inputs) + "\n", text=True,
                                  capture_output=True, check=True)

        for case, row in zip(cases, proc.stdout.splitlines(), strict=True):
            unit, stopped, pitch, lost, age = case
            yaw, material, jam, dx, dy, dz = map(float, row.split())
            pivot, tip = barrel(unit, stopped, material)
            length = dist(pivot, tip)
            x, y, z = [(b - a) / length for a, b in zip(pivot, tip)]
            self.assertLess(dist((x, y, z), (dx, dy, dz)), 1e-9)
            self.assertAlmostEqual(yaw + degrees(atan2(y, x)), 0.0)
            if not stopped:
                self.assertAlmostEqual(yaw, 0.0)
            expected = {0: 0, 0.12: 0.15625, 0.24: 0.5, 0.36: 0.84375, 0.48: 1, 30: 1}[age] * lost
            self.assertAlmostEqual(jam, expected)
            self.assertAlmostEqual(degrees(asin(z)), pitch * (1 - expected) - 6.5 * expected)
