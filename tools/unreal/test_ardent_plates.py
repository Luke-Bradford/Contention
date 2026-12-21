"""Tests for the #1187 moving Ardent plates binding: the compiled-in tables are what Codex's generators make (plates_table.py), and
setup_ardent_plates.py agrees with the C++ side (ContentionPlates.h/.cpp) and with Codex's importers and releases. Reads the files
as text; the table check runs Codex's NumPy generators (no engine needed).

  python -m unittest discover -s tools/unreal -v
"""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


HEADER = read("Source", "Contention", "Public", "ContentionPlates.h")
SOURCE = read("Source", "Contention", "Private", "ContentionPlates.cpp")
SETUP = read("tools", "unreal", "setup_ardent_plates.py")
ARDENT_IMPORT = read("tools", "art", "court", "ardent_import.py")
SPUR_IMPORT = read("tools", "art", "court", "spur_import.py")
SKIN = read("tools", "art", "court", "ardent_skin.py")
SIDES = read("tools", "art", "court", "ardent_sides.h")


def setup_constant(name):
    """A module-level constant of setup_ardent_plates.py, read without importing it (it imports unreal)."""
    for node in ast.parse(SETUP).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"setup_ardent_plates.py has no {name}")


def cpp_mesh_names():
    body = re.search(r"static const TCHAR\* const Names\[\] = \{(.*?)\};", SOURCE, re.S).group(1)
    return re.findall(r'TEXT\("([A-Za-z_]+)"\)', body)


class TablesMatchTheGenerators(unittest.TestCase):
    def test_check_passes(self):
        # Codex's generators need NumPy (the CI job installs it for tools/art).
        if importlib.util.find_spec("numpy") is None:
            self.skipTest("NumPy is not installed")
        result = subprocess.run([sys.executable, "-B", os.path.join(HERE, "plates_table.py"), "--check"], capture_output=True,
                                text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_table_names_the_pinned_hashes(self):
        inl = read("Source", "Contention", "Private", "ContentionPlatesTable.inl")
        for raw, release in (("plate.raw", "ardent_damage.json"), ("Deep.raw", "spur_release.json"),
                             ("Lift.raw", "spur_release.json"), ("Fold.raw", "spur_release.json")):
            pin = json.loads(read("tools", "art", "court", release))[raw]
            self.assertIn(f"sha256 {pin} ({release})", inl)


class SetupMatchesTheCpp(unittest.TestCase):
    def test_folder(self):
        folder = re.search(r'inline const TCHAR\* const Folder = TEXT\("([^"]+)"\);', HEADER).group(1)
        self.assertEqual(setup_constant("FOLDER"), folder)

    def test_mesh_names_in_enum_order(self):
        names = [n for _, _, _, kit in setup_constant("KITS") for n in kit]
        # The plate kit is the first six meshes (ContentionPlates::PlateKitMeshes); #1250's stowage meshes follow
        # (setup_pannier.py, test_pannier_binding.py).
        cpp = cpp_mesh_names()
        self.assertEqual(names, cpp[:len(names)])
        self.assertEqual(cpp[len(names):], ["SM_Pannier_Carrier", "SM_Pannier_Cage", "SM_Pannier_Load"])
        self.assertIn("inline constexpr int32 PlateKitMeshes = static_cast<int32>(EMesh::Carrier);", HEADER)
        enum = re.search(r"enum class EMesh : uint8\s*\{(.*?)\};", HEADER, re.S).group(1)
        self.assertEqual(re.findall(r"\b([A-Z][a-z]+),", enum),
                         ["Rail", "Rack", "Plate", "Deep", "Lift", "Fold", "Carrier", "Cage", "Load"])
        self.assertEqual([n.split("_")[-1] for n in names], ["Rail", "Rack", "Plate", "Deep", "Lift", "Fold"])

    def test_custom_floats_are_codexs_slots(self):
        slots = ast.literal_eval(re.search(r"SLOTS = (\(.*?\))", SKIN).group(1))
        floats = int(re.search(r"inline constexpr int32 CustomFloats = (\d+);", HEADER).group(1))
        self.assertEqual(len(slots), floats)
        self.assertEqual(slots, ("PaintSeed", "Damage", "HitX", "HitZ", "Heat", "Offset"))
        self.assertIn("std::array<float,6> pack(int i, float heat) const", SIDES)

    def test_stations(self):
        self.assertEqual(int(re.search(r"inline constexpr int32 Stations = (\d+);", HEADER).group(1)),
                         int(re.search(r"inline constexpr int count = (\d+);", SIDES).group(1)))


class SetupMatchesCodexsImporters(unittest.TestCase):
    def test_lifts_are_ardent_imports(self):
        lifts = ast.literal_eval(re.search(r"zip\(rows, (\(.*?\)), strict=True\)", ARDENT_IMPORT).group(1))
        order = ("SM_Ardent_Rail", "SM_Ardent_Rack", "SM_Ardent_Plate")
        rows = json.loads(read("tools", "art", "court", "ardent_damage.json"))
        self.assertTrue(all(f"{n}.fbx" in rows for n in order))
        self.assertEqual(setup_constant("LIFTS"), dict(zip(order, lifts)))

    def test_material_names_are_ardent_imports(self):
        self.assertIn("finish('M_' + name[3:], lift)", ARDENT_IMPORT)
        self.assertEqual(setup_constant("PLATE_MATERIAL"), "M_Ardent_Plate")
        self.assertIn('ardent_import.DEST + "/M_Ardent_Plate"', SPUR_IMPORT)

    def test_releases_are_the_ones_read(self):
        kits = setup_constant("KITS")
        self.assertEqual([k[2] for k in kits], ["ardent_damage.json", "spur_release.json"])
        for _, _, release, names in kits:
            pins = json.loads(read("tools", "art", "court", release))
            for name in names:
                self.assertIn(f"{name}.fbx", pins)
                self.assertIn(f"{name}.json", pins)


if __name__ == "__main__":
    unittest.main()
