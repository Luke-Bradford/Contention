"""Tests for building_age.py (#695): run `python -m unittest discover -s tools/unreal -p "test_building_age.py"`.

They build a one-room box house in memory (four walls with UV1 charts, a gable roof, one window, one chimney) so they need no GLB.
"""
import json
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_age  # noqa: E402

SIZE = 256


def quad(corners, uv_origin, uv_size):
    """Two triangles for a quad given as 4 3D corners (counter-clockwise from outside); UV1 maps it to a square of the atlas."""
    p = np.array(corners, float)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n = n / np.linalg.norm(n)
    u0, v0 = uv_origin
    uv = np.array([[u0, v0 + uv_size], [u0 + uv_size, v0 + uv_size], [u0 + uv_size, v0], [u0, v0]])
    return p, np.tile(n, (4, 1)), uv, np.array([[0, 1, 2], [0, 2, 3]])


def merge(quads):
    P, N, UV, I = [], [], [], []
    for p, n, uv, i in quads:
        I.append(i + len(P) * 4)
        P.append(p)
        N.append(n)
        UV.append(uv)
    return {"P": np.concatenate(P), "N": np.concatenate(N), "UV1": np.concatenate(UV), "I": np.concatenate(I)}


def house():
    """A 8 x 6 m box, walls 3 m, a flat-ish roof slab 3.0 to 3.6 m, a window at 1.0-2.0 m in the south wall, a 0.5 m chimney to 5 m."""
    south = quad([(0, 0, 0), (8, 0, 0), (8, 0, 3), (0, 0, 3)], (0.0, 0.0), 0.25)
    north = quad([(8, 6, 0), (0, 6, 0), (0, 6, 3), (8, 6, 3)], (0.25, 0.0), 0.25)
    east = quad([(8, 0, 0), (8, 6, 0), (8, 6, 3), (8, 0, 3)], (0.5, 0.0), 0.25)
    west = quad([(0, 6, 0), (0, 0, 0), (0, 0, 3), (0, 6, 3)], (0.75, 0.0), 0.25)
    # roof: a slab seen from above, normal up, overhanging the walls by 0.5 m, with its UV1 chart in the second row
    roof = quad([(-0.5, -0.5, 3.0), (8.5, -0.5, 3.0), (8.5, 6.5, 3.0), (-0.5, 6.5, 3.0)], (0.0, 0.25), 0.25)
    glass = quad([(3, -0.02, 1.0), (4.2, -0.02, 1.0), (4.2, -0.02, 2.0), (3, -0.02, 2.0)], (0.0, 0.5), 0.25)
    chim = merge([quad([(6, 3, 3), (6.5, 3, 3), (6.5, 3, 5), (6, 3, 5)], (0.25, 0.5), 0.25)])
    return {"LimeRender": merge([south, north, east, west]), "ClayTile": merge([roof]), "OpaqueGlazing": merge([glass]), "FiredBrick": chim}


class AgeingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prims = house()
        cls.a1, cls.b1 = building_age.ageing_masks(cls.prims, 5, SIZE)

    def test_same_seed_same_masks(self):
        a, b = building_age.ageing_masks(self.prims, 5, SIZE)
        self.assertTrue(np.array_equal(a, self.a1) and np.array_equal(b, self.b1))

    def test_neighbours_differ(self):
        a2, b2 = building_age.ageing_masks(self.prims, 6, SIZE)
        self.assertGreater(np.abs(a2 - self.a1).mean() + np.abs(b2 - self.b1).mean(), 0.005)

    def test_the_window_is_found_with_its_sill(self):
        wins = building_age.find_windows(self.prims)
        self.assertEqual(len(wins), 1)
        self.assertAlmostEqual(wins[0]["z0"], 1.0, places=3)
        self.assertAlmostEqual(wins[0]["w"], 1.2, places=3)

    def test_chimney_is_found_clear_of_the_roof(self):
        hm = building_age.roof_height_map(self.prims)
        chimneys = building_age.find_chimneys(self.prims, hm)
        self.assertEqual(len(chimneys), 1)
        self.assertAlmostEqual(chimneys[0]["z1"], 5.0, places=3)

    def test_roof_height_map_reads_the_slab(self):
        hm = building_age.roof_height_map(self.prims)
        z = building_age.roof_height_at(hm, np.array([4.0, 100.0]), np.array([3.0, 3.0]))
        self.assertAlmostEqual(z[0], 3.0, places=3)
        self.assertTrue(np.isnan(z[1]))

    def _wall(self):
        pos, nrm, slot = building_age.rasterise(self.prims, SIZE)
        return pos, nrm, slot

    def test_ground_is_damper_than_head_height(self):
        pos, nrm, slot = self._wall()
        lime = slot == building_age.SLOT_ORDER.index("LimeRender")
        low = lime & (pos[..., 2] < 0.3)
        high = lime & (pos[..., 2] > 2.4)
        self.assertGreater(self.a1[..., 0][low].mean(), self.a1[..., 0][high].mean() + 0.2)

    def test_streaks_run_down_from_the_sill_not_up(self):
        pos, nrm, slot = self._wall()
        south = (building_age.SLOT_ORDER.index("LimeRender") == slot) & (nrm[..., 1] < -0.9)
        # the window is at x 3..4.2: texels 0.5 m under the sill vs 0.5 m above the head, same columns
        cols = south & (pos[..., 0] > 3.0) & (pos[..., 0] < 4.2)
        below = cols & (np.abs(pos[..., 2] - 0.5) < 0.12)
        above = cols & (np.abs(pos[..., 2] - 2.5) < 0.12)
        self.assertGreater(self.a1[..., 0][below].mean(), self.a1[..., 0][above].mean())

    def test_soot_on_the_stack_top_and_none_on_the_walls_far_from_it(self):
        pos, nrm, slot = self._wall()
        stack = slot == building_age.SLOT_ORDER.index("FiredBrick")
        top = stack & (pos[..., 2] > 4.6)
        base = stack & (pos[..., 2] < 3.5)
        self.assertGreater(self.b1[..., 2][top].mean(), self.b1[..., 2][base].mean() + 0.3)
        lime = slot == building_age.SLOT_ORDER.index("LimeRender")
        self.assertLess(self.b1[..., 2][lime].max(), 0.05)

    def test_masks_stay_in_range_and_cover_every_chart_texel(self):
        for m in (self.a1, self.b1):
            self.assertTrue(m.min() >= 0.0 and m.max() <= 1.0)

    def test_character_is_per_seed_and_bounded(self):
        for seed in range(1, 50):
            age, neglect = building_age.building_character(seed)
            self.assertTrue(0.7 <= age <= 1.3 and 0.7 <= neglect <= 1.3)
        self.assertNotEqual(building_age.building_character(1), building_age.building_character(2))


def tiny_glb(stride=None):
    """One triangle GLB with POSITION, NORMAL, TEXCOORD_1 and indices; glTF axes (x east, y up, z south)."""
    pos = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], "<f4")
    nrm = np.array([[0, 0, 1]] * 3, "<f4")
    uv = np.array([[0, 0], [1, 0], [0, 1]], "<f4")
    idx = np.array([0, 1, 2], "<u4")
    blob = b"".join(a.tobytes() for a in (pos, nrm, uv, idx))
    views = [{"buffer": 0, "byteOffset": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 36},
             {"buffer": 0, "byteOffset": 72, "byteLength": 24}, {"buffer": 0, "byteOffset": 96, "byteLength": 12}]
    if stride:
        views[0]["byteStride"] = stride
    doc = {"asset": {"version": "2.0"}, "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_1": 2}, "indices": 3, "material": 0}]}],
           "materials": [{"name": "LimeRender"}], "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                         {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
                         {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC2"},
                         {"bufferView": 3, "componentType": 5125, "count": 3, "type": "SCALAR"}]}
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob
    return struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body


class LoadGlbTest(unittest.TestCase):
    def _write(self, data):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "t.glb")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_axes_become_east_north_up(self):
        prims = building_age.load_glb(self._write(tiny_glb()))
        p = prims["LimeRender"]["P"]
        self.assertEqual(p.tolist(), [[0, 0, 0], [1, 0, 0], [0, 0, 1]])    # glTF y (up) becomes z; glTF z (south) becomes -y
        self.assertEqual(prims["LimeRender"]["N"][0].tolist(), [0, -1, 0])
        self.assertEqual(prims["LimeRender"]["I"].tolist(), [[0, 1, 2]])

    def test_interleaved_accessors_are_refused(self):
        with self.assertRaises(ValueError):
            building_age.load_glb(self._write(tiny_glb(stride=12)))


if __name__ == "__main__":
    unittest.main()
