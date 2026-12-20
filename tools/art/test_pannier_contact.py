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
        with TemporaryDirectory() as tmp:
            surface = Path(tmp) / "load.raw"
            exe = Path(tmp) / "contact.exe"
            source = str(COURT / "pannier_check.cpp")
            # Generate the same triangle stream as the FBX batch, without Blender.
            subprocess.run([sys.executable, "-B", "-c",
                            "from ardent_export import raw; from pannier_mesh import load; "
                            "from pathlib import Path; import sys; "
                            "Path(sys.argv[1]).write_bytes(raw(load()))", str(surface)],
                           cwd=COURT, check=True)
            if sys.platform == "win32" and shutil.which("cl"):
                command = ["cl", "/nologo", "/std:c++20", "/EHsc", source, "/Fe:" + str(exe)]
            elif sys.platform == "win32" and not shutil.which("c++"):
                self.skipTest("Use the Visual Studio developer shell for the C++ fixture")
            else:
                command = ["c++", "-std=c++20", source, "-o", str(exe)]
            subprocess.run(command, cwd=tmp, check=True)
            result = subprocess.run([str(exe), str(surface)], cwd=tmp, check=True,
                                    text=True, stdout=subprocess.PIPE)
            # Seed, penetration, local X and Z, heat, lateral coordinate in cm.
            expected = [0.35, 2, -169.388, 115.084, 0, 20]
            actual = json.loads(result.stdout)
            self.assertIsInstance(actual, list)
            for value, pin in zip(actual, expected, strict=True):
                self.assertAlmostEqual(value, pin, delta=.002)


if __name__ == "__main__":
    unittest.main()
