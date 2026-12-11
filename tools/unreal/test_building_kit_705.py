"""Tests of building_kit_705.py (#705). Run: python -m unittest tools/unreal/test_building_kit_705.py"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_kit_705 as kit  # noqa: E402


def build_glb():
    """A 6 x 4 m wall slab on the south side (z = +2, normal +z) of a 6 x 4 footprint centred on the origin, one pane 0.29 m
    behind the face, and a cast-mineral sill piece to borrow the ageing chart from."""
    binary = bytearray()
    doc = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": 0}], "bufferViews": [], "accessors": [], "materials": [
        {"name": "LimeRender"}, {"name": "OpaqueGlazing"}, {"name": "CastMineral"}], "meshes": [{"primitives": []}]}

    def prim(material, pos, extra_col):
        attrs = {}
        for name, rows, typ in (("POSITION", pos, "VEC3"), ("TEXCOORD_1", [(0.1, 0.1)] * len(pos), "VEC2"),
                                ("COLOR_0", [extra_col] * len(pos), "VEC3")):
            n = len(rows[0])
            payload = b"".join(struct.pack("<" + "f" * n, *r) for r in rows)
            while len(binary) % 4:
                binary.append(0)
            doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(payload)})
            binary.extend(payload)
            doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": 5126, "count": len(rows), "type": typ})
            attrs[name] = len(doc["accessors"]) - 1
        doc["meshes"][0]["primitives"].append({"attributes": attrs, "material": material})

    # wall face at z = 2.0, plus the reveal return at z = 1.71 (pane at 1.71 would be 0.29 behind the face)
    prim(0, [(-3, 0, 2.0), (3, 0, 2.0), (3, 4, 2.0), (-3, 4, 2.0), (-0.5, 1, 1.75), (0.5, 1, 1.75), (0.5, 2, 1.75), (-0.5, 2, 1.75), (-0.6, 0.9, 2.0), (0.6, 0.9, 2.0), (0.6, 2.1, 2.0), (-0.6, 2.1, 2.0)], (0.6, 0.6, 0.6))
    prim(1, [(-0.5, 1, 1.71), (0.5, 1, 1.71), (0.5, 2, 1.71), (-0.5, 2, 1.71)], (0.7, 0.8, 0.9))
    prim(2, [(-0.5, 0.9, 2.1), (0.5, 0.9, 2.1), (0.5, 1.0, 2.0), (-0.5, 1.0, 2.0)], (0.5, 0.5, 0.5))
    return kit.write_glb(doc, binary)


class Kit(unittest.TestCase):
    def test_pane_found_and_id_stable(self):
        doc, binary = kit.read_glb(build_glb())
        found = kit.panes(doc, binary)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["axis"], round(found[0]["at"], 2)), (2, 1.71))
        self.assertEqual(kit.pane_id(found[0]), kit.pane_id(dict(found[0])))
        self.assertTrue(0.0 <= kit.pane_id(found[0]) < 1.0)

    def test_pane_ids_differ_between_positions(self):
        a = {"axis": 2, "at": 1.71, "lo": -0.5, "hi": 0.5, "y0": 1.0, "y1": 2.0}
        b = dict(a, lo=2.5, hi=3.5)
        self.assertNotEqual(kit.pane_id(a), kit.pane_id(b))

    def test_kit_adds_lintel_in_front_of_the_glass_and_writes_ids(self):
        out, report = kit.kit_glb(build_glb(), [(-3, -2), (3, -2), (3, 2), (-3, 2)], (0, 0), [])
        self.assertEqual(report["panes"], 1)
        self.assertEqual(report["lintels"], 1)
        self.assertEqual(report["plinth_boxes"], 4)
        doc, binary = kit.read_glb(out)
        glass = kit.primitive_of(doc, "OpaqueGlazing")
        reds = {c[0] for c in kit.read_accessor(doc, binary, glass["attributes"]["COLOR_0"])}
        self.assertEqual(len(reds), 1)
        self.assertNotEqual(reds, {0.7})
        added = doc["meshes"][0]["primitives"][-1]
        pos = kit.read_accessor(doc, binary, added["attributes"]["POSITION"])
        self.assertEqual(len(pos), 24 * (report["boxes"]))
        # every lintel vertex that sits above the window head is in front of or at the wall plane
        lintel = [p for p in pos if 2.05 < p[1] < 2.3]
        self.assertTrue(lintel)
        self.assertTrue(all(1.9 <= p[2] <= 2.1 for p in lintel))

    def test_door_leaves_a_gap_in_the_plinth(self):
        square = [(-3, -2), (3, -2), (3, 2), (-3, 2)]
        whole = kit.plinth_boxes(square, (0, 0), [])
        gap = kit.plinth_boxes(square, (0, 0), [(0.0, -2.0, 1.0)])   # a door in the south wall (north = -2)
        self.assertEqual(len(whole), 4)
        self.assertEqual(len(gap), 5)    # the south edge is split into two pieces

    def test_plinth_meets_the_ground_and_is_proud_of_the_wall(self):
        square = [(-3, -2), (3, -2), (3, 2), (-3, 2)]
        for lo, hi in kit.plinth_boxes(square, (0, 0), []):
            self.assertLess(lo[1], 0.0)
            self.assertGreater(hi[1], 0.3)
        xs = [p for lo, hi in kit.plinth_boxes(square, (0, 0), []) for p in (lo[0], hi[0])]
        self.assertAlmostEqual(max(xs), 3 + kit.PLINTH_PROUD_M, places=3)

    def test_rejects_other_files(self):
        with self.assertRaises(ValueError):
            kit.read_glb(b"not a glb at all, but long enough......")


if __name__ == "__main__":
    unittest.main()
