"""Tests for the #1174 install: ltv_marks_rules.py (setup_ltv_marks.py's folders, names, release checks and door LOD sizes) and
ltv_paint_table.py, against Codex's door_lods.py, crease.py, closed_release.json and dent_release.json, and the C++ paths.
Codex's modules are loaded from tools/art/court (no engine); the C++ is read as text.

  python -m unittest discover -s tools/unreal -v
"""
import copy
import importlib.util
import json
import os
import re
import unittest

import ltv_doors_table
import ltv_marks_rules as rules
import ltv_paint_table as table

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex(name):
    spec = importlib.util.spec_from_file_location(f"codex_{name}", os.path.join(COURT, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and pure functions: no engine
    return module


LODS = codex("door_lods")
CREASE = codex("crease")
with open(os.path.join(COURT, "closed_release.json"), encoding="utf-8") as fh:
    CLOSED = json.load(fh)
with open(os.path.join(COURT, "dent_release.json"), encoding="utf-8") as fh:
    DENT = json.load(fh)
PAINT_H = read("Source", "Contention", "Public", "ContentionLtvPaint.h")
PAINT_CPP = read("Source", "Contention", "Private", "ContentionLtvPaint.cpp")
DOORS_CPP = read("Source", "Contention", "Private", "ContentionLtvDoors.cpp")


class DoorLods(unittest.TestCase):
    def test_matches_codex(self):
        for panel, carrier in ((60.0, 320.0), (95.5, 301.2), (1.0, 2.0)):
            self.assertEqual(rules.door_lod_sizes(panel, carrier), LODS.screen_sizes(panel, carrier))

    def test_refuses_what_codex_refuses(self):
        for panel, carrier in ((320.0, 320.0), (0.0, 320.0), (float("nan"), 320.0), (60.0, float("inf"))):
            with self.assertRaises(ValueError):
                LODS.screen_sizes(panel, carrier)
            with self.assertRaises(ValueError):
                rules.door_lod_sizes(panel, carrier)

    def test_hull_sizes(self):
        self.assertEqual(rules.LOD_SCREEN_SIZES, (1.0, 0.3, 0.12))  # CLOSED_HULLS.md 3


class Closed(unittest.TestCase):
    def test_release_accepted(self):
        files = rules.closed_files(CLOSED, copy.deepcopy(CLOSED), ltv_doors_table.DOORS_SHA256)
        self.assertEqual(len(files), 12)
        self.assertIn("adc_ltv_closed_damaged_lod2.fbx", files)

    def test_release_refused(self):
        other = copy.deepcopy(CLOSED)
        other["files"]["adc_ltv_closed_damaged_lod2.fbx"]["triangles"] = 1
        with self.assertRaises(ValueError):
            rules.closed_files(CLOSED, other, ltv_doors_table.DOORS_SHA256)       # hulls.json is not the release
        with self.assertRaises(ValueError):
            rules.closed_files(CLOSED, copy.deepcopy(CLOSED), "0" * 64)            # another split kit
        short = copy.deepcopy(CLOSED)
        del short["files"]["edp_ltv_closed_intact_lod0.fbx"]
        with self.assertRaises(ValueError):
            rules.closed_files(short, copy.deepcopy(short), ltv_doors_table.DOORS_SHA256)
        bad = copy.deepcopy(CLOSED)
        bad["files"]["edp_ltv_closed_intact_lod0.fbx"]["sha256"] = "x"
        with self.assertRaises(ValueError):
            rules.closed_files(bad, copy.deepcopy(bad), ltv_doors_table.DOORS_SHA256)

    def test_names_match_the_cpp(self):
        self.assertEqual(rules.closed_name("edp_ltv", "damaged"), "SM_edp_ltv_closed_damaged")
        self.assertEqual(rules.closed_fbx("adc_ltv", "intact", 1), "adc_ltv_closed_intact_lod1.fbx")
        self.assertIn(f'ClosedFolder = TEXT("{rules.CLOSED}")', DOORS_CPP)
        self.assertIn('TEXT("SM_%s_closed_%s")', DOORS_CPP)
        self.assertEqual(rules.run13_hull("adc_ltv", "damaged"), "/Game/Units/Vehicles/SM_adc_ltv_Hull_Damaged")
        self.assertEqual(rules.damaged_carrier("edp_ltv"), "/Game/Units/Vehicles/Doors/SM_edp_ltv_damaged_carrier")
        self.assertEqual(len(rules.driving_panels("adc_ltv")), 12)
        with self.assertRaises(ValueError):
            rules.closed_name("adc_mbt", "intact")


class Dent(unittest.TestCase):
    def test_release_pins_the_build_inputs(self):
        packages = rules.dent_release(DENT, CREASE.PIN, CREASE.MASK_PIN)
        self.assertEqual(len(packages), rules.DENT_ASSETS)
        self.assertEqual(DENT["plates"], table.PLATES_SHA256)   # the same plates.json as the compiled-in sheets
        with self.assertRaises(ValueError):
            rules.dent_release(DENT, "0" * 64, CREASE.MASK_PIN)
        with self.assertRaises(ValueError):
            rules.dent_release(DENT, CREASE.PIN, "0" * 64)

    def test_instances_match_codex_and_the_cpp(self):
        for mesh, side, _ in CREASE.bindings():
            path = rules.dent_instance(mesh)
            self.assertEqual(path, f"{rules.DENT}/MI_{mesh[3:]}")
            self.assertTrue(any(k.endswith(f"/MI_{mesh[3:]}.uasset") for k in DENT["sha256"]), mesh)
            self.assertIn(side, rules.SIDES)
        self.assertIn(f'DentFolder = TEXT("{rules.DENT}")', PAINT_CPP)
        self.assertIn(f'PlateFolder = TEXT("{rules.PLATE}")', PAINT_CPP)
        with self.assertRaises(ValueError):
            rules.dent_instance("SM_adc_ltv_neg_front_whole")


class PaintTable(unittest.TestCase):
    def doc(self):
        quad = [[-159.0, -4.0, -11.0], [0.0, -4.0, -11.0], [-1.0, 0.0, 40.0], [-154.0, 0.0, 40.0]]
        return {table.mesh_name(u, b, k, s): copy.deepcopy(quad)
                for u in table.UNITS for b in table.BODIES for k in table.KEYS for s in table.SHAPES}

    def test_rows_in_enum_order(self):
        rows = table.sheets(self.doc())
        self.assertEqual(len(rows), 96)
        self.assertEqual(rows[0][:4], ("adc_ltv", 0, 0, 0))
        self.assertEqual(rows[-1][:4], ("edp_ltv", 3, 3, 2))
        text = table.render(self.doc(), "c" * 64)
        self.assertEqual(text.count('{TEXT("'), 96)
        self.assertIn('GLtvPaintSha256 = TEXT("' + "c" * 64 + '")', text)

    def test_names_match_crease(self):
        names = {table.mesh_name(u, b, k, "bent") for u in table.UNITS for b in table.BODIES for k in table.KEYS}
        self.assertEqual(names, {m for m, _, _ in CREASE.bindings()})

    def test_refuses_bad_packs(self):
        missing = self.doc()
        del missing["SM_edp_ltv_turret_off_pos_rear_bent"]
        extra = self.doc()
        extra["SM_adc_ltv_spare"] = extra["SM_adc_ltv_neg_front_whole"]
        nan = self.doc()
        nan["SM_adc_ltv_neg_front_whole"][0][0] = float("nan")
        three = self.doc()
        three["SM_adc_ltv_neg_front_whole"].pop()
        for doc in (missing, extra, nan, three, []):
            with self.assertRaises(ValueError):
                table.sheets(doc)

    def test_pin_is_codex(self):
        self.assertEqual(table.PLATES_SHA256, CREASE.PIN)
        self.assertIn("c974e16f6beec1cdd56bf8a1f95c6daf9bbdea2c38374c404b078f2959182c91  plates.json", read("tools", "art", "court", "PLATE_SCARS.md"))

    def test_enum_orders_match_the_cpp(self):
        self.assertTrue(re.search(r"Driving,\s+Burnt,\s+Disabled,\s+TurretOff,", PAINT_H))
        self.assertEqual(table.KEYS, ltv_doors_table.KEYS)
        self.assertEqual(table.SHAPES, ltv_doors_table.SHAPES)

    def test_committed_table_is_this_generators(self):
        text = read("Source", "Contention", "Private", "ContentionLtvPaintTable.inl")
        self.assertTrue(text.startswith(table.HEADER + "\n" + table.SHA_LINE.format(table.PLATES_SHA256)))
        self.assertEqual(text.count('{TEXT("'), 96)


if __name__ == "__main__":
    unittest.main()
