"""Tests for the #1250 turret stowage binding: setup_pannier.py, the C++ side (ContentionPlates.h/.cpp) and Codex's Pannier files
(tools/art/court/pannier_*.py, pannier_contact.h, the release jsons) agree. Reads the files as text; no engine needed. When
Codex's packs are on this machine (the main checkout's Saved/Court), the traced tables' headers are checked against the counts the
C++ refuses any other file by.

  python -m unittest discover -s tools/unreal -v
"""
import ast
import json
import os
import re
import struct
import subprocess
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


HEADER = read("Source", "Contention", "Public", "ContentionPlates.h")
SOURCE = read("Source", "Contention", "Private", "ContentionPlates.cpp")
VIEW = read("Source", "Contention", "Private", "ContentionBattleView.cpp")
SETUP = read("tools", "unreal", "setup_pannier.py")
CONTACT = read("tools", "art", "court", "pannier_contact.h")
IMPORT = read("tools", "art", "court", "pannier_import.py")
STUDY = read("tools", "art", "court", "pannier_study.py")
RELEASE = json.loads(read("tools", "art", "court", "pannier_release.json"))
STEEL = json.loads(read("tools", "art", "court", "steel_release.json"))


def setup_constant(name):
    """A module-level constant of setup_pannier.py, by its literal."""
    for node in ast.parse(SETUP).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"setup_pannier.py has no {name}")


def header_string(name):
    m = re.search(rf'inline const TCHAR\* const {name} = TEXT\("([^"]*)"\);', HEADER)
    if not m:
        raise AssertionError(f"ContentionPlates.h has no {name}")
    return m.group(1)


def header_counts(name):
    m = re.search(rf"inline constexpr uint32 {name}\[2\] = \{{(\d+), (\d+)\}};", HEADER)
    if not m:
        raise AssertionError(f"ContentionPlates.h has no {name}")
    return int(m.group(1)), int(m.group(2))


def main_checkout():
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


class Folders(unittest.TestCase):
    def test_same_folder_and_table_dir(self):
        self.assertEqual(setup_constant("FOLDER"), header_string("Folder"))
        self.assertEqual(setup_constant("TABLE_DIR"), header_string("PannierTableDir"))

    def test_table_files(self):
        names = [row[2] for row in setup_constant("TABLES")]
        self.assertEqual(names, [header_string("PannierLoadFile"), header_string("PannierHullFile"),
                                 header_string("PannierTurretFile")])

    def test_tables_are_the_pinned_ones(self):
        pins = {"pannier_release.json": RELEASE, "steel_release.json": STEEL["sha256"]}
        for _, src, _, release, key in setup_constant("TABLES"):
            self.assertIn(key, pins[release], f"{release} pins no {key}")
            if release == "steel_release.json":
                self.assertEqual(key, src, "a Steel907 table's key is its path in the pack")
        self.assertEqual(RELEASE["surface"], pins["pannier_release.json"]["surface"])

    def test_sources_are_pinned(self):
        for src in setup_constant("SOURCES"):
            self.assertIn(src, STEEL["source_content_sha256"])


class Meshes(unittest.TestCase):
    def test_kinds_in_codex_order(self):
        # pannier_import.install: zip(("Cage", "Load", "Carrier"), release["meshes"], strict=True)
        self.assertIn('zip(("Cage", "Load", "Carrier"), release["meshes"], strict=True)', IMPORT)
        self.assertEqual(setup_constant("KINDS"), ("Cage", "Load", "Carrier"))
        self.assertEqual([r["name"] for r in RELEASE["meshes"]], ["SM_Pannier_" + k for k in setup_constant("KINDS")])

    def test_setup_builds_with_codex_create(self):
        # create() builds into its module's DEST; install() is not called (it wants a private Reload project).
        self.assertIn("def create(tasks, assets):", IMPORT)
        self.assertIn('pannier_import.DEST = FOLDER', SETUP)
        self.assertIn("pannier_import.create(", SETUP)
        self.assertNotIn(".install(", SETUP)

    def test_mesh_names_in_cpp_order(self):
        names = re.search(r"static const TCHAR\* const Names\[\] = \{(.*?)\};", SOURCE, re.S).group(1)
        names = re.findall(r'TEXT\("([^"]+)"\)', names)
        self.assertEqual(names[-3:], ["SM_Pannier_Carrier", "SM_Pannier_Cage", "SM_Pannier_Load"])
        enum = re.search(r"enum class EMesh : uint8\s*\{(.*?)\};", HEADER, re.S).group(1)
        self.assertEqual([e.strip() for e in enum.split(",") if e.strip()][-4:], ["Carrier", "Cage", "Load", "Count"])

    def test_triangles_in_the_cpp_test(self):
        tests = read("Source", "Contention", "Private", "ContentionPannierTests.cpp")
        by_name = {r["name"]: r["triangles"] for r in RELEASE["meshes"]}
        want = "{%d, %d, %d}" % (by_name["SM_Pannier_Carrier"], by_name["SM_Pannier_Cage"], by_name["SM_Pannier_Load"])
        self.assertIn(f"const int32 Triangles[] = {want};", tests)

    def test_one_unit_and_kit_yaw(self):
        for row in RELEASE["meshes"]:
            self.assertEqual(row["unit"], "adc_mbt")
            self.assertEqual(row["local_yaw_deg"], -90)


class Contact(unittest.TestCase):
    def test_pack_order(self):
        # PANNIER.md: "pack(seed, heat) in existing Ardent order with Offset carrying the lateral coordinate".
        self.assertIn("return {seed,float(damage),float(tear.x),float(tear.z),heat,float(tear.y)};", CONTACT)

    def test_seeds_are_the_study_ones(self):
        # pannier_study.py: mount("Carrier", base, 0.17); mount("Cage", seat, 0.35); mount("Load", seat, 0.35)
        self.assertIn('mount("Carrier", base, 0.17)', STUDY)
        self.assertIn('mount("Cage", seat, 0.35)', STUDY)
        self.assertIn('mount("Load", seat, 0.35)', STUDY)
        self.assertIn("inline constexpr float CarrierSeed = 0.17f;", HEADER)
        self.assertIn("inline constexpr float CargoSeed = 0.35f;", HEADER)

    def test_lifetime_reset_and_record(self):
        self.assertIn("State->Cargo.reset(Key);", SOURCE)
        self.assertIn("State->Cargo.record(Key, CargoSequence, T.Load, Mount, Part, Start, Face, VerdictOf(bPenetration))", SOURCE)

    def test_switch(self):
        self.assertIn('TEXT("Contention.Pannier")', VIEW)
        self.assertIn('TEXT("Contention.CargoHit")', VIEW)


@unittest.skipUnless((main_checkout() / "Saved/Court/Pannier916Kit/Art/load.raw").is_file()
                     and (main_checkout() / "Saved/Court/Steel907/Mesh/adc_mbt_Turret.raw").is_file(),
                     "Codex's packs are not on this machine (CI)")
class Packs(unittest.TestCase):
    def test_table_headers(self):
        root = main_checkout()
        for (pack, src, _, _, _), counts in zip(setup_constant("TABLES"),
                                               ("PannierLoadCounts", "PannierHullCounts", "PannierTurretCounts")):
            folder = {"pannier": "Saved/Court/Pannier916Kit", "steel": "Saved/Court/Steel907"}[pack]
            with open(root / folder / src, "rb") as fh:
                vertices, indices = struct.unpack("<II", fh.read(8))
            self.assertEqual((vertices, indices // 3), header_counts(counts), src)


if __name__ == "__main__":
    unittest.main()
