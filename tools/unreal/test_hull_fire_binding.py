"""Tests for the #907 step 6 hull fire binding: the C++ side (ContentionHullFire.h/.cpp and its generated light table) agrees with
setup_hull_fire.py, hull_fire_table.py and Codex's hull_fire.py / hull_import.py / hull_fire_release.json. Reads the files as text:
no engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import importlib.util
import os
import re
import unittest

import hull_fire_table

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex(name):
    spec = importlib.util.spec_from_file_location(f"codex_{name}", os.path.join(REPO, "tools", "art", "court", f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HULL = codex("hull_fire")  # pure Python: no engine, no NumPy
HEADER = read("Source", "Contention", "Public", "ContentionHullFire.h")
SOURCE = read("Source", "Contention", "Private", "ContentionHullFire.cpp")
SETUP = read("tools", "unreal", "setup_hull_fire.py")


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name} = ([^;]+);", HEADER)
    if not match:
        raise AssertionError(f"ContentionHullFire.h has no {name}")
    return match.group(1).strip()


def number(text):
    return float(text.rstrip("f"))


class HullFireBinding(unittest.TestCase):
    def test_box_constants_are_hull_fires(self):
        self.assertEqual(number(header_value("WidthM")), HULL.WIDTH)
        self.assertEqual(number(header_value("HeightM")), HULL.HEIGHT)
        self.assertEqual(number(header_value("DropM")), HULL.DROP)
        self.assertEqual(number(header_value("MaxLean")), HULL.MAX_LEAN)
        self.assertEqual(number(header_value("FieldVoxelsZ")), HULL.SIZE[2])
        self.assertEqual(int(header_value("Frames")), hull_fire_table.FRAMES)

    def test_eleven_floats_in_the_slot_order(self):
        slots = HULL.SLOTS[HULL.NAME]
        self.assertEqual(int(header_value("Floats")), len(slots))
        packed = re.search(r"const float Controls\[Floats\] = \{(.*?)\};", SOURCE, re.S)
        self.assertIsNotNone(packed)
        # Hot -> Cycle, L.Heat -> Heat, Lean.X -> LeanX, SunXY.Y -> SunY, L.BottomM -> Bottom, L.TopM -> Top.
        rename = {"Hot": "Cycle", "L.Heat": "Heat", "Lean.X": "LeanX", "Lean.Y": "LeanY", "Sky": "Sky", "Drift": "Drift",
                  "L.Oil": "Oil", "SunXY.X": "SunX", "SunXY.Y": "SunY", "L.BottomM": "Bottom", "L.TopM": "Top"}
        fields = [rename.get(f.strip(), f.strip()) for f in packed.group(1).split(",")]
        self.assertEqual(fields, list(slots))

    def test_cue_formulas_are_hull_fires(self):
        # The two clock periods and the lamp height, written as hull_fire.cue writes them.
        python = read("tools", "art", "court", "hull_fire.py")
        self.assertIn("(.92+.16*phase)/2.5", python)
        self.assertIn("(1.05-.10*phase)*12./64.", python)
        self.assertIn("SIZE[2]*.085*(.42+.58*sqrt(heat))*altitude-DROP", python)
        self.assertIn("(0.92 + 0.16 * P) / 2.5", SOURCE)
        self.assertIn("(1.05 - 0.10 * P) * 12.0 / 64.0", SOURCE)
        self.assertIn("FieldVoxelsZ * 0.085f * (0.42f + 0.58f * FMath::Sqrt(L.Heat)) * Altitude - DropM", SOURCE)

    def test_material_path_is_the_folder_setup_builds(self):
        out = re.search(r'^OUT = "([^"]+)"', SETUP, re.M)
        self.assertIsNotNone(out)
        path = re.fullmatch(r'TEXT\("([^"]+)"\)', header_value("MaterialPath"))
        self.assertIsNotNone(path)
        self.assertEqual(path.group(1), f"{out.group(1)}/M_HullFire.M_HullFire")

    def test_setup_points_codex_builder_at_the_roof_columns_volume(self):
        import_py = read("tools", "art", "court", "hull_import.py")
        codex_root = re.search(r"^ROOT = '([^']+)'", import_py, re.M).group(1)
        codex_column = re.search(r"^COLUMN = '([^']+)'", import_py, re.M).group(1)
        self.assertIn(f'CODEX_ROOT = "{codex_root}"', SETUP)
        self.assertIn(f'CODEX_COLUMN = "{codex_column}"', SETUP)
        roof_out = re.search(r'^OUT = "([^"]+)"', read("tools", "unreal", "setup_roof_column.py"), re.M).group(1)
        self.assertIn(f'COLUMN = "{roof_out}/V_RoofSmoke"', SETUP)

    def test_committed_table_is_the_pinned_json(self):
        self.assertEqual(hull_fire_table.main(["hull_fire_table.py", "--check"]), 0)
        table = read("Source", "Contention", "Private", "ContentionHullFireLight.inl")
        self.assertEqual(hull_fire_table.committed_sha(table), hull_fire_table.pin())
        self.assertEqual(len(re.findall(r"^\t\{[0-9.]+f, [0-9.]+f\},$", table, re.M)), hull_fire_table.FRAMES)

    def test_table_refuses_what_cue_would(self):
        good = [{"gain": .9, "rise": .3}] * 64
        self.assertEqual(len(hull_fire_table.rows(good)), 64)
        for bad in (good[:-1], good[:-1] + [{"gain": .7, "rise": .3}], good[:-1] + [{"gain": .9, "rise": 1.}],
                    good[:-1] + [{"gain": .9, "rise": float("nan")}], good[:-1] + [{"gain": .9, "rise": .3, "x": 1}],
                    good[:-1] + [{"gain": True, "rise": .3}]):
            with self.assertRaises(ValueError):
                hull_fire_table.rows(bad)


if __name__ == "__main__":
    unittest.main()
