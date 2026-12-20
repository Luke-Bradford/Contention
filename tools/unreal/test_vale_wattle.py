"""Tests for the Wattle916Kit trial on Brodek Vale (#1230): vale_wattle_rules.py checks a delivery the way the import does, and the
C++ side (ContentionValeWattle.cpp, the map view's breach loader) names the same meshes, in the same folder, with the same sheared
piece per cell as Codex's study row (tools/art/court/wattle_row.py). Reads the files as text: no engine.

  python -m unittest discover -s tools/unreal -v
"""
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

import vale_wattle_rules as rules

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
COURT = REPO / "tools/art/court"
STANDING = json.loads((COURT / "wattle_release.json").read_bytes())
CUT = json.loads((COURT / "wattle_cut.json").read_bytes())
INSTALL = json.loads((COURT / "wattle_install.json").read_bytes())


def read(*parts):
    return (REPO.joinpath(*parts)).read_text(encoding="utf-8")


def delivery(folder, rows, payload):
    """A fake delivery folder: hedges.json, and per row an FBX of `payload(row)` bytes with a sidecar whose sha256 matches it."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for row in rows:
        data = payload(row)
        row = dict(row, sha256=hashlib.sha256(data).hexdigest())
        (folder / (row["name"] + ".fbx")).write_bytes(data)
        (folder / (row["name"] + ".json")).write_text(json.dumps(row), encoding="utf-8")
        out.append(row)
    (folder / "hedges.json").write_text(json.dumps(out), encoding="utf-8")
    return out


class Release(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.standing = delivery(self.folder, STANDING, lambda row: row["name"].encode())
        self.cut = delivery(self.folder / "Cut", CUT, lambda row: row["name"].encode())
        payload = b"uasset"
        self.install = {"Install/Content/Environment/Dressing/Meshes/M_ValeThorn.uasset": hashlib.sha256(payload).hexdigest()}
        target = self.folder / next(iter(self.install))
        target.parent.mkdir(parents=True)
        target.write_bytes(payload)

    def tearDown(self):
        self.temp.cleanup()

    def test_good_delivery(self):
        jobs = rules.check_release(self.folder, self.standing, self.cut, self.install)
        self.assertEqual([row["name"] for _, row in jobs], rules.STANDING + rules.CUT)
        self.assertEqual(jobs[-1][0], self.folder / "Cut" / "SM_hedge_cut_2.fbx")

    def test_other_release(self):
        with self.assertRaisesRegex(ValueError, "not the committed Wattle release"):
            rules.check_release(self.folder, self.standing[:6], self.cut)

    def test_other_cut_release(self):
        with self.assertRaisesRegex(ValueError, "not the committed Wattle cut release"):
            rules.check_release(self.folder, self.standing, self.cut[:2])

    def test_changed_fbx(self):
        (self.folder / "Cut" / "SM_hedge_cut_1.fbx").write_bytes(b"cut")
        with self.assertRaisesRegex(ValueError, "SM_hedge_cut_1.fbx: sha256"):
            rules.check_release(self.folder, self.standing, self.cut)

    def test_changed_sidecar(self):
        (self.folder / "SM_hedge_2.json").write_text(json.dumps(dict(self.standing[2], triangles=1)), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "sidecar differs"):
            rules.check_release(self.folder, self.standing, self.cut)

    def test_missing_file(self):
        (self.folder / "SM_hedge_6.fbx").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            rules.check_release(self.folder, self.standing, self.cut)

    def test_install_hash(self):
        rel = next(iter(self.install))
        (self.folder / rel).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "differs from wattle_install.json"):
            rules.check_release(self.folder, self.standing, self.cut, self.install)

    def test_install_missing(self):
        with self.assertRaisesRegex(ValueError, "missing from the pack"):
            rules.check_release(self.folder, self.standing, self.cut, {"Install/Content/absent.uasset": "0" * 64})

    def test_no_folder(self):
        with self.assertRaisesRegex(ValueError, "no Wattle delivery"):
            rules.check_release(self.folder / "absent", self.standing, self.cut)


class Binding(unittest.TestCase):
    def test_release_shape(self):
        self.assertEqual([r["name"] for r in STANDING], rules.STANDING)
        self.assertEqual([r["name"] for r in CUT], rules.CUT)
        for row in STANDING + CUT:
            self.assertEqual(row["slots"], [rules.SLOT])
        # the issue's file list: seven standing, three sheared, the Thorn material
        self.assertEqual(sorted(Path(p).stem for p in INSTALL), sorted(rules.STANDING + rules.CUT + [rules.MATERIAL]))

    def test_cpp_lists_the_release(self):
        source = read("Source", "Contention", "Private", "ContentionValeWattle.cpp")
        block = re.search(r"const TCHAR\* const Pieces\[\] = \{(.*?)\};", source, re.S)
        self.assertIsNotNone(block)
        self.assertEqual(sorted(re.findall(r'TEXT\("([a-z0-9_]+)"\)', block.group(1))), rules.dressing_names(STANDING + CUT))
        cut = re.search(r"const TCHAR\* const CutPieces\[\] = \{(.*?)\};", source, re.S)
        self.assertEqual(re.findall(r'TEXT\("([a-z0-9_]+)"\)', cut.group(1)), [n[3:] for n in rules.CUT])

    def test_cpp_folder(self):
        header = read("Source", "Contention", "Public", "ContentionValeWattle.h")
        self.assertIn(f'inline constexpr TCHAR Folder[] = TEXT("{rules.KIT_FOLDER}");', header)

    def test_the_breach_loader_uses_the_pick(self):
        view = read("Source", "Contention", "Private", "ContentionMapView.cpp")
        self.assertIn("const FName Cut = ContentionValeWattle::BreachMesh(C, bValeWattle);", view)
        self.assertNotIn("CutHedges", view)

    def test_codex_material_values(self):
        # vale_thorn_import: material('M_ValeThorn', BRUSH, two_sided=False); vale_hauler_import.material: roughness .72, metallic 0
        thorn = read("tools", "art", "court", "vale_thorn_import.py")
        self.assertIn("mat = material('M_ValeThorn', BRUSH, two_sided=False)", thorn)
        codex = read("tools", "art", "court", "vale_hauler_import.py")
        self.assertIn("((prop.MP_ROUGHNESS, .72), (prop.MP_METALLIC, 0. if dest == BRUSH else .14))", codex)
        self.assertEqual((rules.ROUGHNESS, rules.METALLIC), (0.72, 0.0))
        # Codex's import_part leaves build_nanite at the FBX importer's default (off); the trial turns it on (rules.NANITE: measured)
        self.assertNotIn("nanite", read("tools", "art", "court", "vale_hauler_import.py").lower())
        self.assertTrue(rules.NANITE)

    def test_import_keeps_the_area_in_the_distance(self):
        # the engine's enum member (EngineTypes.h ENaniteShapePreservation::PreserveArea), set and read back by the import
        self.assertEqual(rules.SHAPE_PRESERVATION, "PRESERVE_AREA")
        script = read("tools", "unreal", "import_vale_wattle.py")
        self.assertIn("ns.shape_preservation = getattr(unreal.NaniteShapePreservation, rules.SHAPE_PRESERVATION)", script)
        self.assertIn("shape != getattr(unreal.NaniteShapePreservation, rules.SHAPE_PRESERVATION)", script)


if __name__ == "__main__":
    unittest.main()
