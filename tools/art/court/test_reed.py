"""Regression checks for west lane dressing, without the private editor project."""

import json
import runpy
from unittest.mock import MagicMock, patch
import sys
import unittest
from pathlib import Path

import numpy as np

from reed_field import N, X, Y, exclusions, root_map, scatter
from reed_mesh import Clump, names
from reed_contact import crush
from tread_grade import pressure

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "unreal"))
from asset_import_rules import check_record

sys.path.pop(0)


class Reed(unittest.TestCase):
    def test_release(self):
        rows = json.loads((HERE / "reed_release.json").read_bytes())
        self.assertEqual([row["name"] for row in rows], names())
        self.assertEqual(len({row["sha256"] for row in rows}), 12)
        for row in rows:
            check_record(row)
            _, _, kind, index = row["name"].split("_")
            v, f, c = Clump(kind, int(index)).build()
            self.assertEqual(len(f), row["triangles"])
            self.assertEqual(row["slots"], ["Reed"])
            np.testing.assert_allclose([v.min(0), v.max(0)], row["bounds"], atol=0.00001)
            self.assertTrue(np.all((c >= 0) & (c <= 1)))
            self.assertLess(v[:, 2].min(), 0)
            self.assertLessEqual(len(f), 2800)
            a, b, d = v[f].transpose(1, 0, 2)
            self.assertGreater(np.linalg.norm(np.cross(b - a, d - a), axis=1).min(), 1.0e-8)

    def test_root_apron(self):
        roots = root_map([], [dict(at=[356, 782], height_m=16)], [])
        a, b = (356 - X) * 4, (782 - Y) * 4
        self.assertGreater(roots[b, a], roots[b, a + 8])
        self.assertGreater(roots[b, a + 8], roots[b, a + 23])
        self.assertEqual(roots[b, a + 23], 0)
        self.assertLessEqual(roots.max(), 1)

    def test_exclusions(self):
        box = [[355, 760], [360, 760], [360, 770], [355, 770]]
        for row in [dict(id="bank", type="building"), dict(id="bank", **{"class": "water"})]:
            block = exclusions(dict(terrain=[], features=[dict(row, polygon=box)]))
            self.assertTrue(block[(762 - Y) * 4, (357 - X) * 4])
            self.assertFalse(block[(762 - Y) * 4, (363 - X) * 4])

    def test_growth(self):
        zero = np.zeros((N, N), dtype="f")
        crop = np.zeros((N, N), dtype="uint8")
        crop[:, :360] = 3
        crop[:, 360:560] = 2
        crop[:, 560:760] = 1
        crop[:, 760:870] = 4
        wet = np.ones_like(crop, dtype=bool)
        wet[:400] = False

        def sow():
            return scatter(crop, zero, crop, wet, zero, zero, zero + 1)

        grown = sow()
        self.assertEqual(grown, sow())
        self.assertEqual({row[0] for row in grown}, set(range(8)))
        for k, x, y, a, w, h in grown:
            self.assertGreater(w * h, 0)
            self.assertTrue(255 < x < 479 and 710 < y < 866)
            self.assertGreaterEqual(int((y - Y) * 4), 400)
            self.assertGreaterEqual(int((x - X) * 4), 360)

    def test_normal_and_surface_chain(self):
        # Stand in for the editor's property pins and inspect every link from
        # the first pass. The actual shader compile runs in the Reload study.
        unreal = MagicMock()
        library = unreal.MaterialEditingLibrary
        links = {}
        props = unreal.MaterialProperty
        pins = (props.MP_BASE_COLOR, props.MP_ROUGHNESS, props.MP_NORMAL)
        ground = {p: MagicMock() for p in pins}
        library.get_material_property_input_node.side_effect = lambda mat, p: ground[p]
        library.get_material_property_input_node_output_name.return_value = ""
        library.create_material_expression.side_effect = lambda *_: MagicMock()

        def wire(src, port, dst, name):
            links[dst, name] = src
            return True

        def output(src, port, prop):
            ground[prop] = src
            return True

        library.connect_material_expressions.side_effect = wire
        library.connect_material_property.side_effect = output
        with patch.dict(sys.modules, unreal=unreal):
            graph = runpy.run_path(str(HERE / "tread_material.py"))
        connect = graph["connect"]
        mat = object()
        _, first = connect(mat, object(), prefix="Reed", height="float heightM=0.;")
        previous, last = connect(mat, object())
        self.assertEqual(previous, first)
        self.assertEqual(tuple(ground[p] for p in pins), last)
        surface = links[last[0], ""]
        self.assertIs(links[last[1], ""], surface)
        self.assertIs(links[surface, "Prior"], first[0])
        self.assertIs(links[surface, "Dry"], first[1])
        self.assertIs(links[last[2], "Prior"], first[2])
        self.assertIsNot(links[first[2], "TrackData"], links[last[2], "TrackData"])

    def test_contact(self):
        mask = bytearray([255, 0, 0, 255]) * (1024 * 1024)
        x, y = 360, 780
        self.assertEqual(crush(mask, [], x, y, 1, False), (0.0, 0.0))
        for i in range(6, 13):
            for j in range(-3, 4):
                mask[4 * ((x - 336) * 16 + i + 1024 * ((y - 752) * 16 + j))] = 0
        self.assertEqual(pressure(mask, x, y), 0.0)
        self.assertGreater(crush(mask, [], x, y, 1, False)[0], 0.8)
        self.assertEqual(crush(mask, [], x - 2, y, 1, False)[0], 0)
        self.assertEqual(crush(mask, [(x, y, 0.6)], x, y, 1, True), (1.0, 0.6))
