"""Tests for the #1175 Ardent916 fittings binding: setup_ardent_fittings.py agrees with the C++ side (ContentionFittings.h/.cpp,
ContentionUnitArt.h) and with Codex's export (tools/art/court/brew_export.py, ardent_release.json). Reads the files as text: no
engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import ast
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


HEADER = read("Source", "Contention", "Public", "ContentionFittings.h")
SOURCE = read("Source", "Contention", "Private", "ContentionFittings.cpp")
UNIT_ART = read("Source", "Contention", "Public", "ContentionUnitArt.h")
SETUP = read("tools", "unreal", "setup_ardent_fittings.py")
EXPORT = read("tools", "art", "court", "brew_export.py")
RELEASE = json.loads(read("tools", "art", "court", "ardent_release.json"))


def setup_constant(name):
    """A module-level constant of setup_ardent_fittings.py, read without importing it (it imports unreal)."""
    for node in ast.parse(SETUP).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"setup_ardent_fittings.py has no {name}")


class ArdentFittingsBinding(unittest.TestCase):
    def test_folder_and_names_match_the_cpp_paths(self):
        folder = re.search(r'inline const TCHAR\* const Folder = TEXT\("([^"]+)"\);', HEADER).group(1)
        self.assertEqual(setup_constant("FOLDER"), folder)
        self.assertIn(f'ObjectPath(TEXT("{setup_constant("MATERIAL")}"))', SOURCE)
        # MeshPath's name and the script's asset_name: SM_<unit>_Fitting_<attach>.
        self.assertIn('TEXT("SM_%s_Fitting_%s"), *U, PartName(Part)', SOURCE)
        self.assertIn('return f"SM_{row[\'unit\']}_Fitting_{row[\'attach\']}"', SETUP)

    def test_parts_in_order(self):
        self.assertEqual(setup_constant("ATTACH"), ("Hull", "Turret"))
        enum = re.search(r"enum class EPart : uint8\s*\{\s*Hull,\s*Turret,\s*Count\s*\};", HEADER)
        self.assertIsNotNone(enum)
        self.assertIn('return Part == EPart::Turret ? TEXT("Turret") : TEXT("Hull");', SOURCE)

    def test_kit_yaw_is_the_packs(self):
        kit = re.search(r"inline constexpr float WreckKitYawDeg = (-?[0-9.]+)f;", UNIT_ART).group(1)
        self.assertEqual(float(kit), setup_constant("KIT_YAW_DEG"))
        self.assertIn("local_yaw_deg=-90", EXPORT)
        self.assertIn("inline constexpr float LocalYawDeg = ContentionUnitArt::WreckKitYawDeg;", HEADER)

    def test_release_is_the_pack_the_script_reads(self):
        self.assertEqual(RELEASE["path"], setup_constant("PACK_PATH"))
        self.assertEqual(sorted(RELEASE["sha256"]), sorted(["SM_Ardent_Hull.fbx", "SM_Ardent_Hull.json", "SM_Ardent_Turret.fbx",
                                                            "SM_Ardent_Turret.json", "fittings.json"]))

    def test_burnt_parameter_is_the_vehicle_masters(self):
        burnt = re.search(r'inline const FName VehicleBurntParam\(TEXT\("([^"]+)"\)\);', UNIT_ART).group(1)
        self.assertIn(f'parameter_name="{burnt}"', SETUP)

    def test_study_finish(self):
        # brew_study.py M_Equipment: gain 3.44, roughness .89, specular .11.
        study = read("tools", "art", "court", "brew_study.py")
        self.assertIn('gain.set_editor_property("const_b", 3.44)', study)
        self.assertIn("(ue.MaterialProperty.MP_ROUGHNESS, .89), (ue.MaterialProperty.MP_SPECULAR, .11)", study)
        self.assertEqual((setup_constant("GAIN"), setup_constant("ROUGHNESS"), setup_constant("SPECULAR")), (3.44, 0.89, 0.11))


if __name__ == "__main__":
    unittest.main()
