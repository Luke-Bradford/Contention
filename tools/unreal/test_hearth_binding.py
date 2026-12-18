"""Tests for the #1105 window fire and fallen-roof fire binding: hearth_table.py, and the C++ side (ContentionHearth.h/.cpp and
its generated table) against setup_hearth.py and Codex's builders and references (tools/art/court/hearth.py, hearth_import.py,
gable.py, gable_import.py, the release pins). Reads the files as text: no engine needed, and no pack (CI has none; the release
hashes tie the committed table to the packs).

  python -m unittest discover -s tools/unreal -v
"""
import ast
import importlib.util
import json
import os
import re
import unittest

import hearth_table as ht

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


HEADER = read("Source", "Contention", "Public", "ContentionHearth.h")
SOURCE = read("Source", "Contention", "Private", "ContentionHearth.cpp")
TABLE = read("Source", "Contention", "Private", "ContentionHearthTable.inl")


def header_value(name):
    match = re.search(rf"inline constexpr [^=]*\b{name} = ([^;]+);", HEADER)
    if not match:
        raise AssertionError(f"ContentionHearth.h has no {name}")
    return match.group(1).strip()


def module_constants(path):
    """The top-level tuple and string constants of a Codex builder (it imports unreal, so it is parsed, not run)."""
    tree = ast.parse(read(*path))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                out[node.targets[0].id] = ast.unparse(node.value)
    return out


def hearth_reference():
    """Codex's reference rules (hearth.py imports only math)."""
    spec = importlib.util.spec_from_file_location("contention_hearth_ref", os.path.join(COURT, "hearth.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pieces():
    hole = {"xz_m": [1.5, 1.6], "span_m": [1.0, 1.15], "lintel_m": 2.2}
    odd = {"xz_m": [0.4, 1.0], "span_m": [0.5, 0.6], "lintel_m": 1.3}
    return {"r14_brick_wall_4m_1f_crest_a": {"tile": 3, "openings": [hole, odd]},
            "r14_brick_breach_2m_a": {"tile": 1, "openings": [odd]},
            "r14_brick_wall_1m_1f_crest_a": {"tile": 2, "openings": []}}


def hearth_doc():
    return {"fps": 24, "flux": [0.5] * 64, "first": {"r14_brick_breach_2m_a": 1, "r14_brick_wall_4m_1f_crest_a": 2}}


def gable_doc():
    point = [0.1, 0.2, 0.3]
    return {"fps": 24, "flux": [1.0] * 64, "contacts": {
        "r14_brick_roof_sagged": {"tile": 1, "centre_m": [-1.04, 0, 0.45], "size_m": [1.2, 2.944, 3.3],
                                  "sources_m": [[point] * 6, [point] * 6]}}}


class Rows(unittest.TestCase):
    def test_first_tiles_run_in_sorted_piece_order(self):
        fps, flux, rows, marks = ht.hearth_rows(hearth_doc(), pieces())
        self.assertEqual((fps, len(flux)), (24.0, 64))
        self.assertEqual(rows, [("r14_brick_breach_2m_a", 1, 1), ("r14_brick_wall_4m_1f_crest_a", 2, 2)])
        # Only the regular single bay is a template: tile first + its slot, x, lintel.
        self.assertEqual(marks, [(2, 1.5, 2.2)])

    def test_templates_are_hearth_pys(self):
        ref = hearth_reference()
        doc = hearth_doc()
        self.assertEqual(list(ht.templates(doc["first"], pieces())), list(ref.templates(doc, pieces())))

    def test_rejects_what_the_material_could_not_address(self):
        for bad in (dict(hearth_doc(), first={"r14_brick_breach_2m_a": 1}),                                  # a piece missing
                    dict(hearth_doc(), first={"r14_brick_breach_2m_a": 1, "r14_brick_wall_4m_1f_crest_a": 3}),  # a gap
                    dict(hearth_doc(), flux=[0.5] * 63), dict(hearth_doc(), fps=0)):
            with self.assertRaises(ValueError, msg=repr(bad)):
                ht.hearth_rows(bad, pieces())
        many = pieces()
        many["r14_brick_wall_4m_1f_crest_a"]["openings"] *= 3  # six openings: M_Streak has five slots
        with self.assertRaises(ValueError):
            ht.hearth_rows(hearth_doc(), many)

    def test_gable_rows(self):
        fps, flux, rows = ht.gable_rows(gable_doc())
        self.assertEqual(rows[0][:2], ("r14_brick_roof_sagged", 1))
        for bad in ({"r14_brick_wall_4m_1f_crest_a": gable_doc()["contacts"]["r14_brick_roof_sagged"]},
                    {"r14_brick_roof_sagged": dict(gable_doc()["contacts"]["r14_brick_roof_sagged"], sources_m=[[[0, 0, 0]] * 5] * 2)},
                    {"r14_brick_roof_sagged": dict(gable_doc()["contacts"]["r14_brick_roof_sagged"], size_m=[1, 0, 1])}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                ht.gable_rows(dict(gable_doc(), contacts=bad))

    def test_render_compiles_the_shapes_the_cpp_declares(self):
        text = ht.render(hearth_doc(), "a" * 64, gable_doc(), "b" * 64, pieces())
        self.assertTrue(text.startswith(ht.HEADER))
        self.assertIn('{TEXT("r14_brick_wall_4m_1f_crest_a"), 2, 2},', text)
        self.assertIn("{2, 1.50000f, 2.20000f},", text)
        self.assertIn('{TEXT("r14_brick_roof_sagged"), 1, FVector(-1.04000, 0.00000, 0.45000)', text)


class Committed(unittest.TestCase):
    def test_table_names_the_pinned_releases(self):
        hearth = json.loads(read("tools", "art", "court", "hearth_release.json"))["sha256"]["hearth.json"]
        gable = json.loads(read("tools", "art", "court", "gable_release.json"))["sha256"]["gable.json"]
        self.assertIn(f'GHearthSha256 = TEXT("{hearth}")', TABLE)
        self.assertIn(f'GGableSha256 = TEXT("{gable}")', TABLE)

    @unittest.skipUnless(all(os.path.isfile(os.path.join(d, f)) for d, f in zip(ht.folders(), ("hearth.json", "gable.json", "ruin_fire.json"))),
                         "no Soot1035 / Gable1035 / Fire1035 pack on this machine")
    def test_table_is_current(self):
        self.assertEqual(TABLE, ht.render(*ht.load()))


class Binding(unittest.TestCase):
    def test_material_paths_are_the_folders_setup_builds(self):
        setup = read("tools", "unreal", "setup_hearth.py")
        hearth_out = re.search(r'^HEARTH_OUT = "([^"]+)"', setup, re.M).group(1)
        gable_out = re.search(r'^GABLE_OUT = "([^"]+)"', setup, re.M).group(1)
        for const, folder, name in (("HoleMaterialPath", hearth_out, "M_Hearth"), ("PaneMaterialPath", hearth_out, "M_HearthPane"),
                                    ("GableMaterialPath", gable_out, "M_Gable")):
            self.assertEqual(header_value(const), f'TEXT("{folder}/{name}.{name}")')
        self.assertEqual(header_value("StreakRoot"), f'TEXT("{hearth_out}")')
        self.assertFalse(hearth_out.startswith("/Game/Bench") or gable_out.startswith("/Game/Bench"))

    def test_setup_points_the_builders_roots(self):
        setup = read("tools", "unreal", "setup_hearth.py")
        hearth = module_constants(("tools", "art", "court", "hearth_import.py"))
        gable = module_constants(("tools", "art", "court", "gable_import.py"))
        self.assertIn(f'CODEX_HEARTH = "{hearth["ROOT"]}"', setup)
        self.assertIn(f'CODEX_GABLE = "{gable["ROOT"]}"', setup)

    def test_floats_are_the_builders(self):
        hearth = module_constants(("tools", "art", "court", "hearth_import.py"))
        glow = hearth["GLOW"]
        glass = ast.literal_eval(read("tools", "art", "court", "hearth_import.py").split("GLASS = GLOW+")[1].splitlines()[0])
        self.assertEqual(header_value("HoleFloats"), str(len(glow)))
        self.assertEqual(header_value("PaneFloats"), str(len(glow) + len(glass)))
        self.assertEqual(header_value("WallFloats"), "10")  # WARM: Coat0..4, Heat0..4
        self.assertEqual(hearth["SLOTS"], ("FirstTile", "WindowCount"))
        self.assertEqual(header_value("FirstTileParameter"), 'TEXT("FirstTile")')
        self.assertEqual(header_value("WindowCountParameter"), 'TEXT("WindowCount")')
        gable = ast.literal_eval(re.search(r"^PARAMS = (.*)$", read("tools", "art", "court", "gable.py"), re.M).group(1))
        self.assertEqual(gable, ("Cycle", "Fire", "MirrorFire", "RoofTile"))
        self.assertEqual(header_value("GableFloats"), str(len(gable)))

    def test_constants_are_hearth_pys(self):
        ref = hearth_reference()
        self.assertEqual(float(header_value("RecessM").rstrip("f")), ref.RECESS_M)
        self.assertEqual(float(header_value("ClockEpsilonS").rstrip("f")), ref.CLOCK_EPSILON_S)
        # panel(): the face 24 mm proud, the margins at most 0.6 m and 2.2 m (C++: PaneProudM, PaneSideMaxM, PaneAboveMaxM).
        centre, size, _ = ref.panel(1.0, 1.0, 9.0, 9.0)
        self.assertAlmostEqual(size[0], 1.0 + 2 * float(header_value("PaneSideMaxM").rstrip("f")))
        self.assertAlmostEqual(size[2], 1.0 + float(header_value("PaneAboveMaxM").rstrip("f")))
        self.assertAlmostEqual(centre[1] + 0.5 * size[1], float(header_value("PaneProudM").rstrip("f")))

    def test_payload_numbers_match_the_reference(self):
        # The C++ test pins payload(index, 20, 2, [None, (0.25, 1, 6)]); this is hearth.py's own answer for the same call.
        ref = hearth_reference()
        index = {"fps": 24, "flux": [i / 64 for i in range(64)]}
        out, fire = ref.payload(index, 20.0, 2, [None, (0.25, 1.0, 6.0)])
        self.assertAlmostEqual(out[1], (0.18 + 0.82 * 0.5) * (0.86 + 0.14 * 0.25))
        self.assertAlmostEqual(out[5 + 1], index["flux"][48])
        self.assertEqual(fire, [(1, (0.75, 1.0, 0.0))])
        self.assertEqual(ref.payload(index, 30.0, 4, [(0, 1, 99)]), ([0.0] * 10, []))


if __name__ == "__main__":
    unittest.main()
