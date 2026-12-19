"""Tests for the #1164 folded-door binding: ltv_crease_rules.py (the folders and paths setup_ltv_crease.py uses), setup_ltv_doors.py
and the engine test agree with Codex's crease.py, crease_import.py and crease_release.json. crease.py is loaded as a module (it
needs no engine); the other files are read as text.

  python -m unittest discover -s tools/unreal -v
"""
import ast
import copy
import importlib.util
import json
import os
import unittest

import ltv_crease_rules as rules

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex_crease():
    spec = importlib.util.spec_from_file_location("codex_crease", os.path.join(COURT, "crease.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # constants and pure functions: no engine
    return module


CREASE = codex_crease()
PAIRS = list(CREASE.bindings())
SETUP = read("tools", "unreal", "setup_ltv_crease.py")
DOORS = read("tools", "unreal", "setup_ltv_doors.py")
TESTS = read("Source", "Contention", "Private", "ContentionLtvDoorsTests.cpp")
with open(os.path.join(COURT, "crease_release.json"), encoding="utf-8") as fh:
    RELEASE = json.load(fh)
PATTERNS = sorted({p for _, _, p in PAIRS})


class CreaseRules(unittest.TestCase):
    def test_codex_root_is_the_one_replaced(self):
        # crease_import writes to its own Bench folder unless pointed elsewhere: setup checks that name before pointing it at OUT.
        self.assertIn(f"ROOT = '{rules.CODEX_ROOT}'", read("tools", "art", "court", "crease_import.py"))
        self.assertTrue(rules.OUT.startswith("/Game/Units/Vehicles/"))
        self.assertNotIn("/Bench", rules.OUT)
        CREASE.check_destination(rules.OUT, rules.CODEX_ROOT)  # Codex's own rule for a separate game folder

    def test_thirty_two_bent_meshes_in_the_kit_folders(self):
        self.assertEqual(len(PAIRS), rules.BINDINGS)
        self.assertEqual(len({name for name, _, _ in PAIRS}), rules.BINDINGS)
        paths = [rules.mesh_path(name, side) for name, side, _ in PAIRS]
        self.assertEqual(len(set(paths)), rules.BINDINGS)
        self.assertEqual(sum(p.startswith(rules.WRECK_DOORS + "/") for p in paths), 24)
        self.assertEqual(sum(p.startswith(rules.DRIVE_DOORS + "/SM_") for p in paths), 8)
        # The folders setup_ltv_doors.py fills (its DRIVE, and Codex's wreck_import.PANELS under its FOLDER).
        self.assertIn(f'DRIVE = "{rules.DRIVE_DOORS}"', DOORS)
        self.assertIn('FOLDER = "/Game/Units/Vehicles/Combat"', DOORS)
        self.assertEqual(rules.WRECK_DOORS, "/Game/Units/Vehicles/Combat/Wreck13/Doors")

    def test_paths_per_mesh(self):
        self.assertEqual(rules.mesh_path("SM_adc_ltv_disabled_neg_rear_bent", "char"),
                         "/Game/Units/Vehicles/Combat/Wreck13/Doors/SM_adc_ltv_disabled_neg_rear_bent")
        self.assertEqual(rules.mesh_path("SM_edp_ltv_pos_front_bent", "edp"), "/Game/Units/Vehicles/Doors/SM_edp_ltv_pos_front_bent")
        self.assertEqual(rules.instance_path("SM_adc_ltv_disabled_neg_rear_bent"),
                         "/Game/Units/Vehicles/Crease/MI_adc_ltv_disabled_neg_rear_bent")
        self.assertEqual(rules.stock_path("SM_edp_ltv_pos_front_bent", "edp"), "/Game/Units/Vehicles/Run13/M_Vehicle_edp")
        self.assertEqual(rules.stock_path("SM_edp_ltv_burnt_pos_front_bent", "char"), rules.WRECK_CHAR)
        self.assertEqual(rules.parent_path("char"), "/Game/Units/Vehicles/Crease/M_Fold_char")
        # Every pair's side agrees with its name (char for the three wreck bodies) and the stock material is the side's.
        for name, side, _ in PAIRS:
            stock = rules.stock_path(name, side)
            self.assertEqual(stock, rules.WRECK_CHAR if side == "char" else f"/Game/Units/Vehicles/Run13/M_Vehicle_{side}")

    def test_refuses_names_and_sides_that_do_not_match(self):
        for bad in ("SM_adc_ltv_neg_front_broken", "SM_adc_ltv_neg_front_bent/../x", "", "SM_xyz_ltv_neg_front_bent",
                    "SM_adc_ltv_neg_front_bent\n", "MI_adc_ltv_neg_front_bent"):
            with self.assertRaises(ValueError, msg=bad):
                rules.instance_path(bad)
        with self.assertRaises(ValueError):
            rules.mesh_path("SM_adc_ltv_neg_front_bent", "char")        # a driving door is not a wreck panel
        with self.assertRaises(ValueError):
            rules.mesh_path("SM_adc_ltv_burnt_neg_front_bent", "adc")   # and a wreck panel is not a driving door
        with self.assertRaises(ValueError):
            rules.parent_path("../x")

    def test_release_pins_the_pack_setup_checks(self):
        pins = rules.release_files(RELEASE, CREASE.PIN, PATTERNS)
        self.assertEqual(pins["crease.json"], CREASE.MASK_PIN)
        self.assertEqual(len(pins), 9)

    def test_release_refusals(self):
        wrong_pin = copy.deepcopy(RELEASE)
        wrong_pin["plates"] = "0" * 64
        missing = copy.deepcopy(RELEASE)
        del missing["sha256"]["T_Fold_adc_neg_front.png"]
        extra = copy.deepcopy(RELEASE)
        extra["sha256"]["T_Fold_extra.png"] = "0" * 64
        not_hex = copy.deepcopy(RELEASE)
        not_hex["sha256"]["crease.json"] = "zz"
        for doc in (wrong_pin, missing, extra, not_hex):
            with self.assertRaises(ValueError):
                rules.release_files(doc, CREASE.PIN, PATTERNS)


class CreaseBinding(unittest.TestCase):
    def test_engine_test_reads_the_folder_setup_writes(self):
        self.assertIn(f'const FString Folder = TEXT("{rules.OUT}/");', TESTS)
        self.assertIn(f"Folded, {rules.BINDINGS}", TESTS)

    def test_door_reimport_relinks_the_fold(self):
        # A fresh kit import puts the bent doors back on stock (CREASE.md step 3: "Repeat after a fresh split kit import").
        main = DOORS.split("def main():", 1)[1]
        self.assertLess(main.index("import_driving(doors)"), main.index("setup_ltv_crease.relink()"))
        self.assertLess(main.index("install_wrecks()"), main.index("setup_ltv_crease.relink()"))
        # setup_ltv_crease must not run its own main() when setup_ltv_doors imports it.
        self.assertIn('if __name__ == "__main__":', SETUP)

    def test_import_has_no_side_effects_and_relink_cannot_abort_the_reimport(self):
        # PR #1170 review: importing setup_ltv_crease runs no git (sources() is called by the parts that read the packs), and a
        # relink failure after the doors are saved is logged, not raised.
        top = [n for n in ast.parse(SETUP).body if isinstance(n, (ast.Assign, ast.Expr))]
        called = {c.func.id for n in top for c in ast.walk(n) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        self.assertFalse(called & {"main_checkout", "sources", "main"}, called)
        main = next(n for n in ast.parse(DOORS).body if isinstance(n, ast.FunctionDef) and n.name == "main")
        guarded = [t for t in main.body if isinstance(t, ast.Try)
                   and any("relink" in ast.unparse(s) for s in t.body)]
        self.assertEqual(len(guarded), 1)
        self.assertNotIn("raise", ast.unparse(guarded[0].handlers[0]))

    def test_codex_globals_are_put_back(self):
        # review lesson 43: a module attribute we point elsewhere is restored in a finally.
        self.assertIn("crease_import.ROOT = rules.OUT\n    try:\n        yield crease, crease_import\n    finally:\n"
                      "        crease_import.ROOT = rules.CODEX_ROOT", SETUP)
        self.assertIn("crease_probe.blank_stage = blank_stage\n    try:", SETUP)
        self.assertIn("finally:\n        crease_probe.blank_stage = theirs\n        for mesh, material in was:", SETUP)


if __name__ == "__main__":
    unittest.main()
