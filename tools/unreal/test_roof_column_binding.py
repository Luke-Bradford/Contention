"""Tests for the #1106 roof column binding: the C++ side (ContentionRoofColumn.h/.cpp and its generated roots table) agrees with
setup_roof_column.py, roof_column_table.py and Codex's builders and guides (tools/art/court/column_import.py, plume_import.py,
column_roots.json, ROOF_SMOKE.md). Reads the files as text: no engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import re
import unittest

import roof_column_table

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


HEADER = read("Source", "Contention", "Public", "ContentionRoofColumn.h")
SOURCE = read("Source", "Contention", "Private", "ContentionRoofColumn.cpp")


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name} = ([^;]+);", HEADER)
    if not match:
        raise AssertionError(f"ContentionRoofColumn.h has no {name}")
    return match.group(1).strip()


class RoofColumnBinding(unittest.TestCase):
    def test_material_paths_are_the_folder_setup_builds(self):
        out = re.search(r'^OUT = "([^"]+)"', read("tools", "unreal", "setup_roof_column.py"), re.M)
        self.assertIsNotNone(out)
        for const, name in (("PlumeMaterialPath", "M_RoofPlume"), ("SmokeMaterialPath", "M_RoofSmoke")):
            path = re.fullmatch(r'TEXT\("([^"]+)"\)', header_value(const))
            self.assertIsNotNone(path, const)
            self.assertEqual(path.group(1), f"{out.group(1)}/{name}.{name}")

    def test_eleven_floats_in_the_builders_order(self):
        # column_import.INPUTS is the order of the material's PerInstanceCustomData indices (data_index=i).
        inputs = re.search(r"^INPUTS = dict\((.*?)\)$", read("tools", "art", "court", "column_import.py"), re.M | re.S)
        self.assertIsNotNone(inputs)
        names = re.findall(r"(\w+)=", inputs.group(1))
        self.assertEqual(len(names), 11)
        self.assertEqual(header_value("Floats"), str(len(names)))
        packed = re.search(r"const float V\[\] = \{(.*?)\};", SOURCE, re.S)
        self.assertIsNotNone(packed)
        # P.Cycle -> Cycle, P.Heading.CosYaw -> CosYaw, P.Sun.X -> SunX, P.Span.StartM -> StartM.
        fields = [f.strip() for f in packed.group(1).split(",")]
        mapped = [f.replace("P.Sun.", "Sun").split(".")[-1] for f in fields]
        self.assertEqual(mapped, names)

    def test_plume_composition_is_plume_imports(self):
        program = "column.RAY + MARCH + column.SHADE + STOP + column.RESULT"
        self.assertIn(program, read("tools", "art", "court", "plume_import.py"))
        self.assertIn("column.RAY + plume.MARCH + column.SHADE + plume.STOP + column.RESULT", read("tools", "unreal", "setup_roof_column.py"))

    def test_setup_checks_the_release_pins(self):
        setup = read("tools", "unreal", "setup_roof_column.py")
        pins = json.loads(read("tools", "art", "court", "column_release.json"))["sha256"]
        for name in ("column.json", "T_RoofSlices.png"):
            self.assertIn(f'"{name}"', setup)
            self.assertIn(name, pins)
        self.assertIn("'/Game/Bench/Court/RoofSmoke'", read("tools", "art", "court", "column_import.py"))

    def test_shared_field_is_never_deleted(self):
        # #1162: the editor's delete is a force delete, so the sheet and volume other materials read (HULL_FIRE.md) are kept or
        # updated in place; only the materials are deleted, and those only when nothing else references them.
        setup = read("tools", "unreal", "setup_roof_column.py")
        shared = re.search(r"^SHARED = \[(.*?)\]$", setup, re.M)
        materials = re.search(r"^MATERIALS = \[(.*?)\]$", setup, re.M)
        self.assertIsNotNone(shared)
        self.assertIsNotNone(materials)
        self.assertEqual(re.findall(r'"(\w+)"', shared.group(1)), ["T_RoofSlices", "V_RoofSmoke"])
        self.assertNotIn("T_RoofSlices", materials.group(1))
        self.assertNotIn("V_RoofSmoke", materials.group(1))
        column = read("tools", "art", "court", "column_import.py")
        self.assertIn("SHEET = 'T_RoofSlices'", column)
        self.assertIn("FIELD = 'V_RoofSmoke'", column)
        self.assertIn("'/Game/Bench/Court/RoofSmoke/V_RoofSmoke'", read("tools", "art", "court", "hull_import.py"))
        # One delete call, in delete_materials(), behind the referencer check.
        self.assertEqual(setup.count("eal.delete_asset("), 1)
        body = setup[setup.index("def delete_materials("):setup.index("def save(")]
        self.assertIn("for name in MATERIALS", body)
        self.assertLess(body.index("outside_referencers("), body.index("eal.delete_asset("))

    def test_cube_and_loop_are_the_guides(self):
        guide = read("tools", "art", "court", "ROOF_SMOKE.md")
        self.assertIn("`(18 + 32*s, 18, 32)`", guide)
        self.assertIn("`root + 1600*(s*CosYaw, s*SinYaw, 1)`", guide)
        self.assertIn("One loop takes 64/12 s", guide)
        self.assertIn("clamped to 0–1.25", guide)
        self.assertEqual(header_value("WidthM"), "18.f")
        self.assertEqual(header_value("TallM"), "32.f")
        self.assertEqual(header_value("LoopS"), "64.f / 12.f")
        self.assertEqual(header_value("MaxLean"), "1.25f")

    def test_near_fade_is_the_issues(self):
        # #1106 step 3: a tenth within 12 m of the eye, easing to 1 by 28 m.
        self.assertEqual(header_value("NearFadeFromM"), "12.f")
        self.assertEqual(header_value("NearFadeToM"), "28.f")
        self.assertEqual(header_value("NearFadeFloor"), "0.1f")


class RootsTable(unittest.TestCase):
    def test_committed_table_is_column_roots_json(self):
        self.assertEqual(read("Source", "Contention", "Private", "ContentionRoofColumnTable.inl"), roof_column_table.build())

    def test_only_village_house_2_moves_east(self):
        rows = roof_column_table.rows(json.loads(read("tools", "art", "court", "column_roots.json")))
        self.assertEqual([r[0] for r in rows if r[1] != 0], ["village_house_2"])
        self.assertEqual([r[1] for r in rows if r[0] == "village_house_2"], [2.0])

    def test_rejects_what_the_cpp_could_not_use(self):
        good = {"east_m": 0, "roof_m": 6.0, "root_m": 4.0, "local_en_m": [0.5, -0.5]}
        self.assertEqual(roof_column_table.rows({"village_cottage": good}), [("village_cottage", 0.0, 4.0, 0.5, -0.5)])
        for bad in ({"SM_cottage": good}, {"cottage": dict(good, root_m=7.0)}, {"cottage": dict(good, root_m=-1)},
                    {"cottage": dict(good, east_m=float("nan"))}, {"cottage": dict(good, local_en_m=[1])},
                    {"cottage": dict(good, roof_m=True)}, {}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                roof_column_table.rows(bad)


if __name__ == "__main__":
    unittest.main()
