"""Tests for the #1173 ammunition fire gas binding: the C++ side (ContentionBrew.h/.cpp) agrees with setup_brew.py and Codex's
brew.py / brew_import.py / hull_import.py. Reads the files as text and loads brew.py (pure Python): no engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import importlib.util
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex(name):
    """A private instance of one of Codex's pure modules; brew.py imports hull_fire by name, so the court folder is on the path."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location(f"codex_{name}", os.path.join(COURT, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BREW = codex("brew")
HEADER = read("Source", "Contention", "Public", "ContentionBrew.h")
SOURCE = read("Source", "Contention", "Private", "ContentionBrew.cpp")
TESTS = read("Source", "Contention", "Private", "ContentionBrewTests.cpp")
SETUP = read("tools", "unreal", "setup_brew.py")


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name} = ([^;]+);", HEADER)
    if not match:
        raise AssertionError(f"ContentionBrew.h has no {name}")
    return match.group(1).strip()


class BrewBinding(unittest.TestCase):
    def test_constants_are_brews(self):
        self.assertEqual(float(header_value("EndS").rstrip("f")), BREW.END)
        self.assertEqual(int(header_value("Frames")), BREW.FRAMES)
        self.assertEqual(int(header_value("EventFloats")), len(BREW.SLOTS[BREW.NAME]) - 11)
        self.assertEqual(header_value("Floats"), "ContentionHullFire::Floats + EventFloats")
        self.assertEqual(len(BREW.SLOTS[BREW.NAME]), 14)

    def test_event_slots_in_order(self):
        self.assertEqual(BREW.SLOTS[BREW.NAME][-3:], ("BurstFrame", "BurstAngle", "BurstScale"))
        packed = re.search(r"const float Burst\[EventFloats\] = \{(.*?)\};", SOURCE, re.S)
        self.assertIsNotNone(packed)
        self.assertEqual([f.strip() for f in packed.group(1).split(",")], ["E.Frame", "E.Angle", "E.Scale"])

    def test_event_formulas_are_brews(self):
        python = read("tools", "art", "court", "brew.py")
        self.assertIn("speed = 5.+3.*((phase*17.) % 1.)", python)
        self.assertIn("frame = (FRAMES-1)*log1p(speed*(seconds/END))/log1p(speed)", python)
        self.assertIn("width = .81+.19*((phase*11.) % 1.)", python)
        self.assertIn("return (frame, phase*tau, -width if phase < .5 else width)", python)
        self.assertIn("5.0 + 3.0 * Frac(P * 17.0)", SOURCE)
        self.assertIn("(Frames - 1) * std::log1p(Speed * (static_cast<double>(Seconds) / EndS)) / std::log1p(Speed)", SOURCE)
        self.assertIn("0.81 + 0.19 * Frac(P * 11.0)", SOURCE)
        self.assertIn("P * UE_DOUBLE_TWO_PI", SOURCE)
        self.assertIn("P < 0.5 ? -Width : Width", SOURCE)

    def test_cpp_golden_values_are_brews(self):
        # Every {t, phase, frame, angle, scale} row in the automation test is what brew.event returns.
        rows = re.findall(r"^\t\t\{([-0-9.f, ]+)\},$", TESTS, re.M)
        self.assertGreaterEqual(len(rows), 6)
        for row in rows:
            t, phase, frame, angle, scale = (float(v.strip().rstrip("f")) for v in row.split(","))
            want = BREW.event(t, phase, brewed=True)
            self.assertAlmostEqual(frame, want[0], places=5, msg=row)
            self.assertAlmostEqual(angle, want[1], places=5, msg=row)
            self.assertAlmostEqual(scale, want[2], places=5, msg=row)

    def test_material_path_is_the_folder_setup_builds(self):
        out = re.search(r'^OUT = "([^"]+)"', SETUP, re.M)
        self.assertIsNotNone(out)
        path = re.fullmatch(r'TEXT\("([^"]+)"\)', header_value("MaterialPath"))
        self.assertIsNotNone(path)
        self.assertEqual(path.group(1), f"{out.group(1)}/M_Brew.M_Brew")

    def test_setup_points_codex_builder_at_the_lanes_hull_fire(self):
        brew_import = read("tools", "art", "court", "brew_import.py")
        hull_import = read("tools", "art", "court", "hull_import.py")

        def codex_path(text, name):
            return re.search(rf"^{name} = '([^']+)'", text, re.M).group(1)

        self.assertIn(f'CODEX_ROOT = "{codex_path(brew_import, "ROOT")}"', SETUP)
        self.assertIn(f'CODEX_HULL = "{codex_path(hull_import, "ROOT")}"', SETUP)
        self.assertIn(f'CODEX_COLUMN = "{codex_path(hull_import, "COLUMN")}"', SETUP)
        # brew_import reads only ROOT and COLUMN through hull_import: the namespace the setup swaps in carries both.
        self.assertEqual(sorted(set(re.findall(r"hull_import\.(\w+)", brew_import))), ["COLUMN", "ROOT"])
        self.assertIn("types.SimpleNamespace(ROOT=HULL, COLUMN=COLUMN)", SETUP)
        hull_out = re.search(r'^OUT = "([^"]+)"', read("tools", "unreal", "setup_hull_fire.py"), re.M).group(1)
        roof_out = re.search(r'^OUT = "([^"]+)"', read("tools", "unreal", "setup_roof_column.py"), re.M).group(1)
        self.assertIn(f'HULL = "{hull_out}"', SETUP)
        self.assertIn(f'COLUMN = "{roof_out}/V_RoofSmoke"', SETUP)
        self.assertIn('NAMES = ["M_Brew", "V_Brew", "T_Brew"]', SETUP)

    def test_setup_checks_the_sheet_brew_import_reads(self):
        pins = json.loads(read("tools", "art", "court", "brew_release.json"))["sha256"]
        self.assertIn('SHEET = "T_Brew.png"', SETUP)
        self.assertIn("T_Brew.png", pins)
        self.assertRegex(pins["T_Brew.png"], r"^[0-9a-f]{64}$")
        self.assertIn("folder/f'T_{NAME}.png'", read("tools", "art", "court", "brew_import.py"))


if __name__ == "__main__":
    unittest.main()
