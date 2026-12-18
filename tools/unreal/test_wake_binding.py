"""Tests for the #1104 wake strip binding: the C++ side (ContentionVfx.h) agrees with setup_wake.py and with Codex's builder
(tools/art/court/wake_import.py) and guide (WAKE.md). Reads the files as text: no engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name} = ([^;]+);", read("Source", "Contention", "Public", "ContentionVfx.h"))
    if not match:
        raise AssertionError(f"ContentionVfx.h has no {name}")
    return match.group(1).strip()


class WakeBinding(unittest.TestCase):
    def test_material_path_is_the_folder_setup_builds(self):
        path = re.fullmatch(r'TEXT\("([^"]+)"\)', header_value("WakeMaterialPath"))
        self.assertIsNotNone(path)
        out = re.search(r'^OUT = "([^"]+)"', read("tools", "unreal", "setup_wake.py"), re.M)
        self.assertIsNotNone(out)
        self.assertEqual(path.group(1), f"{out.group(1)}/M_Wake.M_Wake")

    def test_six_floats_as_the_material_reads_them(self):
        self.assertEqual(header_value("WakeFloats"), "6")
        builder = read("tools", "art", "court", "wake_import.py")
        # RGB is custom data 0-2 (a 3-vector at index 0), alpha 3, the atlas column 4, age over life 5.
        self.assertIn("MaterialExpressionPerInstanceCustomData3Vector", builder)
        self.assertIn("scale(True, 0,", builder)
        self.assertIn("scale(False, 3,", builder)
        self.assertIn("Variant=param(4), Life=param(5)", builder)

    def test_fade_in_is_the_guides(self):
        self.assertEqual(header_value("WakeFadeInS"), "0.055f")
        self.assertIn("min(1, age / 0.055)", read("tools", "art", "court", "WAKE.md"))

    def test_setup_checks_the_release_png(self):
        setup = read("tools", "unreal", "setup_wake.py")
        self.assertIn('pins["T_Wake.png"]', setup)
        self.assertIn('"T_Wake.png"', read("tools", "art", "court", "wake_release.json"))


if __name__ == "__main__":
    unittest.main()
