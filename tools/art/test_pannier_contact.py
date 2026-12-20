"""Run the actual C++20 contact fixture in the art suite collected by validate."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

COURT = Path(__file__).resolve().parent / "court"


class Contact(unittest.TestCase):
    def test_oblique_roof_hit(self):
        msvc = shutil.which("cl") if sys.platform == "win32" else None
        compiler = msvc or shutil.which("c++")
        if not compiler:
            self.skipTest("Requires a C++20 compiler (cl or c++)")
        with TemporaryDirectory() as tmp:
            surface = Path(tmp) / "load.raw"
            exe = Path(tmp) / ("contact.exe" if sys.platform == "win32" else "contact")
            source = str(COURT / "pannier_check.cpp")
            # Generate the same triangle stream as the FBX batch, without Blender.
            subprocess.run([sys.executable, "-B", "-c",
                            "from ardent_export import raw; from pannier_mesh import load; "
                            "from pathlib import Path; import sys; "
                            "Path(sys.argv[1]).write_bytes(raw(load()))", str(surface)],
                           cwd=COURT, check=True)
            if msvc:
                command = [compiler, "/nologo", "/std:c++20", "/EHsc", source, "/Fe:" + str(exe)]
            else:
                command = [compiler, "-std=c++20", source, "-o", str(exe)]
            subprocess.run(command, cwd=tmp, check=True)
            result = subprocess.run([str(exe), str(surface)], cwd=tmp, check=True,
                                    text=True, stdout=subprocess.PIPE)
            # Seed, penetration, local X and Z, heat, lateral coordinate in cm.
            values = json.loads(result.stdout)
            self.assertIsInstance(values, list)
            seed, damage, x, z, heat, y = values
            self.assertEqual((seed, damage, heat), (0.35, 2, 0))
            # The material resolves a 9 cm tear. Allow 1 mm for platform
            # differences in the generated vertices and intersection math.
            for value, pin in ((x, -169.388), (z, 115.084), (y, 20)):
                self.assertAlmostEqual(value, pin, delta=0.1)


if __name__ == "__main__":
    unittest.main()
