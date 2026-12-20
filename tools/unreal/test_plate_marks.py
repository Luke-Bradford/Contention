"""Tests for the #1229 plate marks binding: setup_plate_marks.py builds the graph Codex's skid_import.run builds, under the path the
battle view loads (ContentionPlates::MarkMaterialPath), and the C++ constants match SKID.md and plate_scuff.h. Reads the files as text
(no engine needed).

  python -m unittest discover -s tools/unreal -v
"""
import ast
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


SETUP = read("tools", "unreal", "setup_plate_marks.py")
SKID_IMPORT = read("tools", "art", "court", "skid_import.py")
SKID = read("tools", "art", "court", "SKID.md")
SCUFF = read("tools", "art", "court", "plate_scuff.h")
HEADER = read("Source", "Contention", "Public", "ContentionPlates.h")


def setup_constant(name):
    """A module-level constant of setup_plate_marks.py, read without importing it (it imports unreal)."""
    for node in ast.parse(SETUP).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"setup_plate_marks.py has no {name}")


def header_constant(name):
    m = re.search(rf"inline constexpr (?:int32|double) {name} = ([0-9.]+);", HEADER)
    if not m:
        raise AssertionError(f"ContentionPlates.h has no {name}")
    return float(m.group(1))


class GraphMatchesCodex(unittest.TestCase):
    def test_connections(self):
        # skid_import.run: `for node, port, prop in ((tint, "", ue.MaterialProperty.MP_BASE_COLOR), ...)`, tint the vertex colour and
        # glint the constant.
        self.assertIn("tint = lib.create_material_expression(mat, ue.MaterialExpressionVertexColor", SKID_IMPORT)
        self.assertIn("glint = lib.create_material_expression(mat, ue.MaterialExpressionConstant", SKID_IMPORT)
        codex = re.findall(r'\((tint|glint), "([A-Z]?)", ue\.MaterialProperty\.(MP_[A-Z_]+)\)', SKID_IMPORT)
        names = {"tint": "VertexColor", "glint": "Constant"}
        self.assertEqual(len(codex), 3, "skid_import.run binds three properties")
        self.assertEqual(tuple((names[n], port, prop) for n, port, prop in codex), setup_constant("GRAPH"))

    def test_specular(self):
        value = float(re.search(r'glint\.set_editor_property\("r", ([0-9.]+)\)', SKID_IMPORT).group(1))
        self.assertEqual(value, setup_constant("SPECULAR"))

    def test_nothing_else_set(self):
        # skid_import.run sets no blend mode, shading model or usage: the factory's defaults, which the setup sets again.
        for prop in ("blend_mode", "shading_model", "two_sided", "used_with_"):
            self.assertNotIn(prop, SKID_IMPORT)

    def test_name_and_path(self):
        self.assertEqual(re.search(r'NAME = "([A-Za-z_]+)"', SKID_IMPORT).group(1), setup_constant("NAME"))
        path = re.search(r'MarkMaterialPath = TEXT\("([^"]+)"\)', HEADER).group(1)
        folder, name = setup_constant("FOLDER"), setup_constant("NAME")
        self.assertEqual(path, f"{folder}/{name}.{name}")
        self.assertFalse(folder.startswith("/Game/Bench"), "never Codex's folder")

    def test_pin(self):
        release = json.loads(read("tools", "art", "court", "skid_release.json"))
        self.assertEqual(list(release), [setup_constant("PINNED")])
        self.assertTrue(setup_constant("PINNED").endswith(f"/{setup_constant('NAME')}.uasset"))
        self.assertIn(setup_constant("PACK").split("/")[-1], SKID)


class ConstantsMatchCodex(unittest.TestCase):
    def test_impulse(self):
        # SKID.md: `if (strike.impulse>75 && trail.record(...))`; plate_scuff.h refuses at or under 75 too.
        self.assertIn("strike.impulse>75", SKID)
        self.assertIn("hit.impulse>75", SCUFF)
        self.assertEqual(header_constant("MarkImpulse"), 75.0)

    def test_limits(self):
        self.assertEqual(int(re.search(r"static constexpr int limit = ([0-9]+);", SCUFF).group(1)), header_constant("MarksPerPiece"))
        self.assertEqual(int(re.search(r"static constexpr int capacity = ([0-9]+);", SCUFF).group(1)), header_constant("MarkFaceCap"))


if __name__ == "__main__":
    unittest.main()
