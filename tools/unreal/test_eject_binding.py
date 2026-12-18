"""Tests for the #1116 surface impact binding: the C++ side (ContentionEject.h/.cpp, its generated pivot table and the component's
emitter list) agrees with setup_eject.py, eject_table.py and Codex's files (tools/art/court/eject.py, eject_import.py,
eject_release.json, EJECT.md, and tools/unreal/build_vfx.py's shell impact). Reads the files as text, and eject.py as a module (it
needs no engine). The table's parity with the bake runs only where Codex's private pack is (it is not in git).

  python -m unittest discover -s tools/unreal -v
"""
import importlib.util
import json
import os
import re
import unittest

import eject_table

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex_eject():
    spec = importlib.util.spec_from_file_location("codex_eject", os.path.join(COURT, "eject.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants, shader text and data(): no engine
    return module


HEADER = read("Source", "Contention", "Public", "ContentionEject.h")
SOURCE = read("Source", "Contention", "Private", "ContentionEject.cpp")
COMPONENT = read("Source", "Contention", "Private", "ContentionVfxComponent.cpp")
TABLE = read("Source", "Contention", "Private", "ContentionEjectTable.inl")
EJECT = codex_eject()


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name}(?:\[[^\]]*\])? = ([^;]+);", HEADER)
    if not match:
        raise AssertionError(f"ContentionEject.h has no {name}")
    return match.group(1).strip()


def cpp_float(text):
    match = re.fullmatch(r"(-?[0-9.]+)f(?: / ([0-9.]+)f)?", text)
    if not match:
        raise AssertionError(f"not a float literal: {text}")
    value = float(match.group(1))
    return value / float(match.group(2)) if match.group(2) else value


class EjectBinding(unittest.TestCase):
    def test_paths_are_the_folder_setup_builds(self):
        setup = read("tools", "unreal", "setup_eject.py")
        out = re.search(r'^OUT = "([^"]+)"', setup, re.M)
        self.assertIsNotNone(out)
        for const, name in (("RoadMaterialPath", "M_road"), ("VergeMaterialPath", "M_verge"), ("RoadChipsPath", "SM_road"),
                            ("VergeChipsPath", "SM_verge"), ("RoadChipMaterialPath", "M_Chip_road"),
                            ("VergeChipMaterialPath", "M_Chip_verge")):
            path = re.fullmatch(r'TEXT\("([^"]+)"\)', header_value(const))
            self.assertIsNotNone(path, const)
            self.assertEqual(path.group(1), f"{out.group(1)}/{name}.{name}")
        # Codex's importer writes to its own folder unless pointed elsewhere: setup checks that folder name before changing it.
        self.assertIn("ROOT = '/Game/Bench/Court/Eject'", read("tools", "art", "court", "eject_import.py"))
        self.assertIn('CODEX_ROOT = "/Game/Bench/Court/Eject"', setup)

    def test_ten_floats_in_eject_py_order(self):
        names = re.findall(r'TEXT\("(\w+)"\)', header_value("FloatNames"))
        self.assertEqual(tuple(names), EJECT.PARAMS)
        self.assertEqual(header_value("Floats"), str(len(EJECT.PARAMS)))
        # Payload packs FInputs in the same order: AgeS, Seed, Amount, Bed(Amount), Light, Sun.X/Y, Drift.X/Y, Busy.
        packed = re.search(r"const float V\[\] = \{(.*?)\};", SOURCE, re.S)
        self.assertIsNotNone(packed)
        fields = [f.strip() for f in packed.group(1).split(",")]
        self.assertEqual(fields, ["In.AgeS", "In.Seed", "In.Amount", "In.Bed", "In.Light", "In.Sun.X", "In.Sun.Y", "In.Drift.X",
                                  "In.Drift.Y", "In.bBusy ? 1.f : 0.f"])
        # The fragment batch takes the first two (EJECT.md step 4; eject_import.solid slots=PARAMS[:2]).
        self.assertEqual(header_value("ChipFloats"), "2")
        self.assertIn("slots=PARAMS[:2]", read("tools", "art", "court", "eject_import.py"))

    def test_box_centre_and_settle_are_eject_pys(self):
        self.assertEqual((cpp_float(header_value("BoxXYM")), cpp_float(header_value("BoxXYM")), cpp_float(header_value("BoxZM"))),
                         EJECT.BOX)
        self.assertAlmostEqual(cpp_float(header_value("CentreM")), EJECT.CENTRE, places=6)
        self.assertAlmostEqual(cpp_float(header_value("SettleS")), EJECT.SECONDS, places=6)
        self.assertEqual(EJECT.CUES, eject_table.CUES)

    def test_plane_checks_are_the_guides(self):
        guide = " ".join(read("tools", "art", "court", "EJECT.md").split())  # the guide's lines wrap anywhere
        self.assertIn("eight equally spaced heights 4 m out", guide)
        self.assertIn("more than 2 cm", guide)
        self.assertIn("16 heights 8 m out with an 8 cm limit", guide)
        self.assertIn("Both rings start on map +X", guide)
        self.assertEqual(header_value("InnerSamples"), "8")
        self.assertEqual(cpp_float(header_value("InnerRingM")), 4.0)
        self.assertEqual(cpp_float(header_value("InnerMissM")), 0.02)
        self.assertEqual(header_value("OuterSamples"), "16")
        self.assertEqual(cpp_float(header_value("OuterRingM")), 8.0)
        self.assertEqual(cpp_float(header_value("OuterMissM")), 0.08)
        self.assertIn("2,880 triangles", guide)
        self.assertEqual(header_value("ChipTriangles"), "2880")
        self.assertIn("length at most 2", guide)
        self.assertEqual(cpp_float(header_value("MaxDriftM")), 2.0)

    def test_replaced_emitters_are_the_shell_impacts(self):
        built = set(re.findall(r'Emitter\("(\w+)", "', read("tools", "unreal", "build_vfx.py")))
        replaced = re.search(r"EjectReplacedEmitters\[\] = \{(.*?)\};", COMPONENT, re.S)
        self.assertIsNotNone(replaced)
        names = re.findall(r'TEXT\("(\w+)"\)', replaced.group(1))
        # The issue: the burst replaces dirt, dust and debris; the flash, fireball and long smoke stay.
        self.assertEqual(names, ["Column", "Debris", "Dust"])
        self.assertTrue(set(names) <= built)
        self.assertEqual(built - set(names), {"Flash", "Fireball", "Smoke"})


class PivotTable(unittest.TestCase):
    def test_table_hashes_are_the_release_pins(self):
        pins = eject_table.pins()
        for cue in eject_table.CUES:
            self.assertIn(f'GEject{cue.capitalize()}Sha256 = TEXT("{pins[cue]}")', TABLE)

    def test_table_has_160_pivots_per_cue(self):
        for cue in eject_table.CUES:
            block = TABLE.split(f"GEject{cue.capitalize()}Pivots[] = {{", 1)[1].split("};", 1)[0]
            self.assertEqual(len(re.findall(r"FVector2f\(", block)), eject_table.PIVOTS, cue)
        self.assertEqual(header_value("Pivots"), str(eject_table.PIVOTS))

    def test_committed_table_is_the_bake(self):
        folder = eject_table.bake_folder()
        if not all(os.path.isfile(os.path.join(folder, f"{cue}.json")) for cue in eject_table.CUES):
            self.skipTest(f"Codex's Eject904 bake is not at {folder} (private pack, not in git)")
        self.assertEqual(TABLE, eject_table.build(folder))

    def test_pivots_convert_and_refuse(self):
        rows = [[1.0, 2.0, 0.1, 0.1, 0.5]] * eject_table.PIVOTS
        self.assertEqual(eject_table.pivots(rows)[0], (100.0, -200.0))  # EJECT.md: negate Y for UE
        for bad in (rows[:-1], [[1.0]] + rows[1:], [[float("nan"), 0.0]] + rows[1:], [[9.0, 0.0]] + rows[1:],
                    [[True, 0.0]] + rows[1:], {"rows": rows}):
            with self.assertRaises(ValueError, msg=repr(bad)[:60]):
                eject_table.pivots(bad)

    def test_release_pins_name_the_eight_bake_files(self):
        bake = json.loads(read("tools", "art", "court", "eject_release.json"))["bake"]
        want = {pattern.format(cue) for cue in eject_table.CUES for pattern in ("{}.json", "SM_{}.fbx", "T_{}.png", "T_{}Bed.png")}
        self.assertEqual(set(bake), want)


if __name__ == "__main__":
    unittest.main()
