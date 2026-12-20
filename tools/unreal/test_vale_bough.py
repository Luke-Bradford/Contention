"""Tests for the Bough916Kit binding on Brodek Vale (#1176): vale_bough_rules.py checks a delivery the way the import does, and the C++
side (ContentionValeBough.cpp, ContentionMapViewTrees.cpp) names the same meshes and the same lying pose Codex's folded crowns were
built for (tools/art/court/bough_export.py). Reads the files as text: no engine.

  python -m unittest discover -s tools/unreal -v
"""
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

import vale_bough_rules as rules

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RELEASE = json.loads((REPO / "tools/art/court/bough_release.json").read_bytes())


def read(*parts):
    return (REPO.joinpath(*parts)).read_text(encoding="utf-8")


def delivery(folder, rows, payload):
    """A fake delivery: bough.json, and per row an FBX of `payload(row)` bytes with a sidecar whose sha256 matches it."""
    out = []
    for row in rows:
        data = payload(row)
        row = dict(row, sha256=hashlib.sha256(data).hexdigest())
        (folder / (row["name"] + ".fbx")).write_bytes(data)
        (folder / (row["name"] + ".json")).write_text(json.dumps(row), encoding="utf-8")
        out.append(row)
    (folder / "bough.json").write_text(json.dumps(out), encoding="utf-8")
    return out


class Release(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        rows = [r for r in RELEASE if r["name"] in ("SM_tree_oak_0", "SM_tree_oak_0_down", "SM_grass_1")]
        self.rows = delivery(self.folder, rows, lambda row: row["name"].encode())

    def tearDown(self):
        self.temp.cleanup()

    def test_good_delivery(self):
        jobs = rules.check_release(self.folder, self.rows)
        self.assertEqual([row["name"] for _, row in jobs], [r["name"] for r in self.rows])

    def test_other_release(self):
        with self.assertRaisesRegex(ValueError, "not the committed Bough release"):
            rules.check_release(self.folder, self.rows[:1])

    def test_changed_fbx(self):
        (self.folder / "SM_grass_1.fbx").write_bytes(b"grass")
        with self.assertRaisesRegex(ValueError, "SM_grass_1.fbx: sha256"):
            rules.check_release(self.folder, self.rows)

    def test_changed_sidecar(self):
        (self.folder / "SM_tree_oak_0.json").write_text(json.dumps(dict(self.rows[0], triangles=1)), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "sidecar differs"):
            rules.check_release(self.folder, self.rows)

    def test_missing_file(self):
        (self.folder / "SM_tree_oak_0_down.fbx").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            rules.check_release(self.folder, self.rows)

    def test_no_folder(self):
        with self.assertRaisesRegex(ValueError, "no Bough delivery"):
            rules.check_release(self.folder / "absent", self.rows)

    def test_folded_without_standing(self):
        rows = delivery(self.folder, [r for r in self.rows if r["name"] != "SM_tree_oak_0"], lambda row: row["name"].encode())
        with self.assertRaisesRegex(ValueError, "no standing tree"):
            rules.check_release(self.folder, rows)


class Binding(unittest.TestCase):
    def test_release_shape(self):
        names = [r["name"] for r in RELEASE]
        self.assertEqual(len(names), 24)
        self.assertEqual(len(rules.dressing_names(RELEASE)), 15)
        self.assertEqual(len(rules.down_names(RELEASE)), 9)
        self.assertTrue(all(n.startswith("tree_") for n in rules.down_names(RELEASE)))

    def test_cpp_lists_the_release(self):
        source = read("Source", "Contention", "Private", "ContentionValeBough.cpp")
        block = re.search(r"const TCHAR\* const Standing\[\] = \{(.*?)\};", source, re.S)
        self.assertIsNotNone(block)
        self.assertEqual(sorted(re.findall(r'TEXT\("([a-z0-9_]+)"\)', block.group(1))), rules.dressing_names(RELEASE))

    def test_cpp_folder(self):
        header = read("Source", "Contention", "Public", "ContentionValeBough.h")
        self.assertIn(f'inline constexpr TCHAR Folder[] = TEXT("{rules.KIT_FOLDER}");', header)

    def test_materials(self):
        for row in RELEASE:
            name = row["name"]
            grass = name.startswith("SM_grass_")
            self.assertEqual(rules.material_for(name), rules.FADE_MATERIAL if grass else rules.MATERIAL)
            self.assertEqual(rules.nanite_for(name), not grass)
            self.assertEqual(row["slots"], [rules.SLOT])

    def test_codex_material_values(self):
        # vale_hauler_import.material(name, BRUSH): roughness .72, metallic 0 for a plant (BRUSH)
        codex = read("tools", "art", "court", "vale_hauler_import.py")
        self.assertIn("((prop.MP_ROUGHNESS, .72), (prop.MP_METALLIC, 0. if dest == BRUSH else .14))", codex)
        self.assertEqual((rules.ROUGHNESS, rules.METALLIC), (0.72, 0.0))

    def test_lying_pose_is_the_one_the_crowns_were_folded_for(self):
        # bough_export.down: the ground side at 0.05 H - 0.05 m from the axis, "+X points down", for a view that lifts the axis by
        # 0.05 H and sinks the foot by 5 cm. The view must still do exactly that.
        export = read("tools", "art", "court", "bough_export.py")
        self.assertIn("floor = 0.05 * h - 0.05", export)
        self.assertIn("In this frame +X points down.", export)
        header = read("Source", "Contention", "Public", "ContentionTreeSwap.h")
        self.assertIn("inline constexpr float LyingLiftPerHeight = 0.05f;", header)
        self.assertIn("inline constexpr float FootSinkCm = 5.f;", header)
        trees = read("Source", "Contention", "Private", "ContentionMapViewTrees.cpp")
        self.assertIn("const FVector Foot = ContentionCoords::ToWorld(AtM, GroundCm - ContentionTrees::FootSinkCm);", trees)
        self.assertIn("At = ContentionTrees::LyingTransform(Foot,", trees)
        swap = read("Source", "Contention", "Private", "ContentionTreeSwap.cpp")
        self.assertIn("return StandingRotation(YawDeg) * FQuat(FVector::YAxisVector, UE_HALF_PI);", swap)
        self.assertIn("(HeightM * LyingLiftPerHeight * CmPerMetre)", swap)
        for row in RELEASE:
            if rules.is_down(row["name"]):
                height = row["bounds"][1][2]
                self.assertAlmostEqual(row["bounds"][1][0], 0.05 * height - 0.05, places=5, msg=row["name"])


if __name__ == "__main__":
    unittest.main()
