"""Tests of building_r20.py (#683). Run: python -m unittest tools/unreal/test_building_r20.py"""
import json
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_r20  # noqa: E402


def good_building(bid="farmhouse"):
    lods = {lod: {"glb": f"glb/{bid}_{lod}.glb", "material_slots": ["LimeRender", "ClayTile"]}
            for lod in building_r20.LODS}
    return {"id": bid, "lods": lods, "ageing_mask": {"file": f"textures/ageing/{bid}_ageing.png"},
            "centroid_map_m": [1.0, 2.0], "footprint_map_m": [[0, 0], [1, 0], [1, 1]]}


def good_manifest():
    return {"shared_texture_sets": {k: {} for k in building_r20.SETS},
            "buildings": [good_building(f"b{i}") for i in range(building_r20.EXPECTED_BUILDINGS)]}


def make_glb(doc):
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    return struct.pack("<III", 0x46546C67, 2, 20 + len(body)) + struct.pack("<II", len(body), 0x4E4F534A) + body


class Manifest(unittest.TestCase):
    def test_good_manifest_passes(self):
        self.assertEqual(building_r20.check_manifest(good_manifest()), [])

    def test_wrong_count_bad_id_and_escaping_paths_are_reported(self):
        m = good_manifest()
        m["buildings"][0]["id"] = "../x"
        m["buildings"][1]["lods"]["lod1"]["glb"] = "../outside.glb"
        m["buildings"][2]["lods"]["lod0"]["material_slots"].append("Mystery")
        m["buildings"].pop()
        text = " ".join(building_r20.check_manifest(m))
        self.assertIn("expected 11", text)
        self.assertIn("bad building id", text)
        self.assertIn("leaves the folder", text)
        self.assertIn("Mystery", text)

    def test_every_set_has_a_repair_tint(self):
        self.assertEqual(set(building_r20.REPAIR_TINT), set(building_r20.SETS))


class Geometry(unittest.TestCase):
    def test_glb_bounds_union_of_primitives(self):
        doc = {"accessors": [{"min": [-1, 0, -2], "max": [1, 3, 2]}, {"min": [-3, 0, 0], "max": [0, 5, 1]}],
               "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}, {"attributes": {"POSITION": 1}}]}]}
        lo, hi = building_r20.glb_bounds(make_glb(doc))
        self.assertEqual((lo, hi), ([-3, 0, -2], [1, 5, 2]))
        self.assertEqual(building_r20.sorted_extents(lo, hi), [4, 4, 5])

    def test_area_centroid_of_an_l_shape(self):
        # A 2x1 box (centroid 1, .5) plus a 1x1 box (.5, 1.5): both coordinates 5/6.
        poly = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
        cx, cy = building_r20.area_centroid(poly)
        self.assertAlmostEqual(cx, 5.0 / 6.0, places=6)
        self.assertAlmostEqual(cy, 5.0 / 6.0, places=6)


def make_glb_mesh(prims, node=None):
    """A GLB with one mesh: prims = [(material name, [(x, y, z)...] corners of quads, 4 per quad, normal (x, y, z))]."""
    materials, binary, views, accessors, primitives = [], b"", [], [], []
    for name, corners, normal in prims:
        if name not in materials:
            materials.append(name)
        pos = b"".join(struct.pack("<fff", *c) for c in corners)
        nrm = b"".join(struct.pack("<fff", *normal) for _ in corners)
        idx = b"".join(struct.pack("<HHHHHH", q, q + 1, q + 2, q, q + 2, q + 3) for q in range(0, len(corners), 4))
        idx += b"\0" * (-len(idx) % 4)
        base = len(accessors)
        for data, kind, comp, count in ((pos, "VEC3", 5126, len(corners)), (nrm, "VEC3", 5126, len(corners)),
                                        (idx, "SCALAR", 5123, len(corners) // 4 * 6)):
            views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)})
            accessor = {"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": kind}
            if kind == "VEC3" and len(accessors) % 3 == 0:
                accessor["min"] = [min(c[i] for c in corners) for i in range(3)]
                accessor["max"] = [max(c[i] for c in corners) for i in range(3)]
            accessors.append(accessor)
            binary += data
        primitives.append({"attributes": {"POSITION": base, "NORMAL": base + 1}, "indices": base + 2,
                           "material": materials.index(name)})
    doc = {"asset": {"version": "2.0"}, "nodes": [node or {"mesh": 0}], "meshes": [{"primitives": primitives}],
           "materials": [{"name": m} for m in materials], "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(binary)}]}
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    total = 12 + 8 + len(body) + 8 + len(binary)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(body), 0x4E4F534A) + body
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


def quad_x(x, z0, z1, y0, y1):
    """A pane in the plane x = const (a wall facing east or west)."""
    return [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)]


def quad_z(z, x0, x1, y0, y1):
    """A pane in the plane z = const (a wall facing north or south)."""
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


class Windows(unittest.TestCase):
    """#708: every pane of the glass becomes a Window_ socket for the garrison's men."""

    def glb(self, node=None):
        east = quad_x(9.0, -3.7, -2.6, 1.0, 2.0) + quad_x(9.0, 1.9, 2.9, 3.9, 4.9)   # two east panes in one primitive
        north = quad_z(-4.0, 1.0, 2.1, 1.0, 2.0)                                       # glTF -z is north
        roof_light = [(0, 6, 0), (1, 6, 0), (1, 6, 1), (0, 6, 1)]
        wall = quad_z(-4.1, -5.0, 5.0, 0.0, 6.0)
        return make_glb_mesh([("OpaqueGlazing", east, (1, 0, 0)), ("OpaqueGlazing", north, (0, 0, -1)),
                              ("OpaqueGlazing", roof_light, (0, 1, 0)), ("LimeRender", wall, (0, 0, -1))], node)

    def test_each_pane_of_the_glass_is_one_window(self):
        panes = building_r20.glazing_panes(self.glb())
        self.assertEqual(len(panes), 3, "two east, one north; not the roof light, not the wall")
        north, east_low, east_high = panes                                             # sorted by facing, then height
        self.assertEqual(north["out"], (0.0, -1.0))
        for got, want in zip(north["centre"], (1.55, 1.5, -4.0)):
            self.assertAlmostEqual(got, want, places=5)
        self.assertAlmostEqual(north["width"], 1.1, places=5)
        self.assertAlmostEqual(north["height"], 1.0, places=5)
        self.assertEqual(east_low["out"], (1.0, 0.0))
        self.assertAlmostEqual(east_low["centre"][1], 1.5, places=5)
        self.assertAlmostEqual(east_low["width"], 1.1, places=5)
        self.assertAlmostEqual(east_high["centre"][1], 4.4, places=5)
        self.assertAlmostEqual(east_high["width"], 1.0, places=5)

    def test_sockets_in_unreal_axes(self):
        sockets = building_r20.window_sockets(building_r20.glazing_panes(self.glb()))
        self.assertEqual([s[0] for s in sockets], ["Window_00", "Window_01", "Window_02"])
        name, loc, yaw, scale = sockets[0]                                             # the north pane
        for got, want in zip(loc, (155.0, -400.0, 150.0)):                             # x, glTF z (south) as Y, glTF y (up) as Z
            self.assertAlmostEqual(got, want, places=3)
        self.assertAlmostEqual(yaw, -90.0)                                             # Unreal -Y is north
        self.assertAlmostEqual(sockets[1][2], 0.0)                                     # east is +X
        self.assertAlmostEqual(scale[0], 1.1, places=5)
        self.assertAlmostEqual(scale[2], 1.0, places=5)
        lo, hi = building_r20.gltf_bounds_cm([-1, 0, -4], [9, 6, 3])
        self.assertEqual((lo, hi), ((-100.0, -400.0, 0.0), (900.0, 300.0, 600.0)))

    def test_a_node_transform_is_refused(self):
        with self.assertRaises(ValueError):
            building_r20.glazing_panes(self.glb({"mesh": 0, "translation": [1, 0, 0]}))


if __name__ == "__main__":
    unittest.main()
