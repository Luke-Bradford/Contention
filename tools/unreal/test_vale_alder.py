"""Tests for the Alder916Kit trial on Brodek Vale (#1251): vale_alder_rules.py checks a delivery the way the import does, names the
same 20 meshes as the C++ side (ContentionValeAlder.cpp and its tests), copies the game material each Alder material stands in for
with Codex's transmission amounts, and import_vale_alder.light still matches the builder it was ported from
(tools/art/court/alder_import.py). Reads the files as text: no engine.

  python -m unittest discover -s tools/unreal -v
"""
import ast
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

import vale_alder_rules as rules
import vale_bough_rules
import vale_wattle_rules

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
COURT = REPO / "tools/art/court"
PINS = json.loads((COURT / "alder_release.json").read_bytes())
INSTALL = json.loads((COURT / "alder_install.json").read_bytes())
# Codex's alder_import.light as ported into import_vale_alder.light (#1251). When Codex changes it, port the change and re-pin.
CODEX_LIGHT_SHA256 = "7f16f09e4e8db8f914bd2755e8db86e11f6054d650eaedbeea22ea4dc8d3580a"


def read(*parts):
    return REPO.joinpath(*parts).read_text(encoding="utf-8")


def cpp_list(text, name):
    """The TEXT("...") names of C++ array `name` in `text`."""
    body = re.search(rf"{name}\[\] = \{{(.*?)\}};", text, re.S)
    if not body:
        raise AssertionError(f"{name} not found")
    return re.findall(r'TEXT\("([^"]+)"\)', body.group(1))


def delivery(root):
    """A fake kit root: Art/alder.json with a row per pinned mesh (an FBX of the name's bytes, a matching sidecar), one Install file,
    and the pins and install table that match it."""
    art = root / "Art"
    art.mkdir(parents=True)
    rows = []
    for name, (triangles, leaf) in PINS["meshes"].items():
        data = name.encode()
        slot = rules.expected_slot(name) if name in rules.DRAWN else "Reed"
        row = {"name": name, "triangles": triangles, "leaf_triangles": leaf, "slots": [slot],
               "sha256": hashlib.sha256(data).hexdigest()}
        (art / (name + ".fbx")).write_bytes(data)
        (art / (name + ".json")).write_text(json.dumps(row), encoding="utf-8")
        rows.append(row)
    raw = json.dumps(rows).encode()
    (art / "alder.json").write_bytes(raw)
    pins = {"manifest": hashlib.sha256(raw).hexdigest(), "meshes": PINS["meshes"]}
    rel = "Install/Content/Bench/Court/Alder/M_Alder_Bough.uasset"
    (root / rel).parent.mkdir(parents=True)
    (root / rel).write_bytes(b"uasset")
    return pins, {rel: hashlib.sha256(b"uasset").hexdigest()}


class Release(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.pins, self.install = delivery(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_good_delivery(self):
        jobs = rules.check_release(self.root, self.pins, self.install)
        self.assertEqual([row["name"] for _, row in jobs], rules.DRAWN)
        self.assertEqual(jobs[0][0], self.root / "Art" / "SM_tree_oak_0.fbx")

    def test_manifest_must_be_pinned(self):
        with self.assertRaisesRegex(ValueError, "not the committed Alder release"):
            rules.check_release(self.root, dict(self.pins, manifest="0" * 64), self.install)

    def test_fbx_hash(self):
        (self.root / "Art/SM_hedge_3.fbx").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SM_hedge_3.fbx: sha256"):
            rules.check_release(self.root, self.pins, self.install)

    def test_sidecar(self):
        (self.root / "Art/SM_grass_1.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SM_grass_1.json: sidecar"):
            rules.check_release(self.root, self.pins, self.install)

    def test_leaf_count_pinned(self):
        meshes = dict(self.pins["meshes"], SM_shrub_0=[902, 107])
        with self.assertRaisesRegex(ValueError, "SM_shrub_0: triangles"):
            rules.check_release(self.root, dict(self.pins, meshes=meshes), self.install)

    def test_install_file(self):
        rel = next(iter(self.install))
        (self.root / rel).write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "sha256 differs from alder_install.json"):
            rules.check_release(self.root, self.pins, self.install)
        (self.root / rel).unlink()
        with self.assertRaisesRegex(ValueError, "missing from the pack"):
            rules.check_release(self.root, self.pins, self.install)

    def test_no_delivery(self):
        with self.assertRaisesRegex(ValueError, "no Alder delivery"):
            rules.check_release(self.root / "nowhere", self.pins, self.install)


class Pins(unittest.TestCase):
    def test_drawn_meshes_are_pinned_and_the_rest_are_reed(self):
        self.assertEqual(len(PINS["meshes"]), 32)
        self.assertTrue(set(rules.DRAWN) <= set(PINS["meshes"]))
        self.assertTrue(all(n.startswith(rules.REED_PREFIX) for n in set(PINS["meshes"]) - set(rules.DRAWN)))
        self.assertEqual(len(INSTALL), 36)

    def test_drawn_meshes_are_bough_and_wattle_names(self):
        bough = {row["name"] for row in json.loads((COURT / "bough_release.json").read_bytes())}
        self.assertTrue(set(rules.FROM_BOUGH) <= bough)
        self.assertEqual(rules.FROM_WATTLE, vale_wattle_rules.STANDING + vale_wattle_rules.CUT)
        self.assertEqual(rules.BOUGH_FOLDER, vale_bough_rules.KIT_FOLDER)
        self.assertEqual(rules.WATTLE_FOLDER, vale_wattle_rules.KIT_FOLDER)

    def test_materials(self):
        self.assertEqual({rules.material_for(n) for n in rules.DRAWN}, set(rules.MATERIALS))
        self.assertEqual(rules.material_for("SM_grass_2"), "M_AlderBoughFade")
        self.assertEqual(rules.material_for("SM_tree_oak_1_down"), "M_AlderBough")
        self.assertEqual(rules.material_for("SM_hedge_cut_0"), "M_AlderThorn")
        self.assertEqual({src for src, _ in rules.MATERIALS.values()},
                         {vale_bough_rules.MATERIAL, vale_bough_rules.FADE_MATERIAL, vale_wattle_rules.MATERIAL})
        for name in rules.FROM_BOUGH:
            # the Alder material copies the one the Bough namesake wears
            self.assertEqual(rules.MATERIALS[rules.material_for(name)][0], vale_bough_rules.material_for(name))


class Codex(unittest.TestCase):
    def setUp(self):
        self.src = read("tools/art/court/alder_import.py")
        self.tree = ast.parse(self.src)

    def test_amounts_are_codex_sources(self):
        (sources,) = [n.value for n in self.tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SOURCES"]
        amounts = {k.value: v.elts[1].value for k, v in zip(sources.keys, sources.values)}
        for name, (_, amount) in rules.MATERIALS.items():
            self.assertEqual(amount, amounts[rules.CODEX_KEY[name]], name)

    def test_light_is_the_ported_one(self):
        (light,) = [n for n in self.tree.body if isinstance(n, ast.FunctionDef) and n.name == "light"]
        text = ast.get_source_segment(self.src, light)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), CODEX_LIGHT_SHA256,
                         "alder_import.light changed: port it into import_vale_alder.light, then re-pin")
        ours = read("tools/unreal/import_vale_alder.py")
        # the port keeps every step of it
        for needle in ("MSM_TWO_SIDED_FOLIAGE", 'set_editor_property("const_b", amount)', "MP_SUBSURFACE_COLOR", "MP_BASE_COLOR",
                       "MaterialExpressionVertexColor", '(tint, "A", scale, "A")', '(scale, "", transmit, "B")',
                       '(tint, "", transmit, "A")', "recompile_material(mat)"):
            self.assertIn(needle, text)
            self.assertIn(needle, ours)


class Cpp(unittest.TestCase):
    def test_lists_match_rules(self):
        cpp = read("Source/Contention/Private/ContentionValeAlder.cpp")
        self.assertEqual(cpp_list(cpp, "FromBough"), [n[3:] for n in rules.FROM_BOUGH])
        self.assertEqual(cpp_list(cpp, "FromWattle"), [n[3:] for n in rules.FROM_WATTLE])
        tests = read("Source/Contention/Private/ContentionValeAlderTests.cpp")
        self.assertEqual(cpp_list(tests, "AlderBough"), [n[3:] for n in rules.FROM_BOUGH])
        self.assertEqual(cpp_list(tests, "AlderWattle"), [n[3:] for n in rules.FROM_WATTLE])

    def test_folder(self):
        header = read("Source/Contention/Public/ContentionValeAlder.h")
        self.assertIn(f'Folder[] = TEXT("{rules.KIT_FOLDER}")', header)


if __name__ == "__main__":
    unittest.main()
