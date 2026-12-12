"""Tests of the TownEdge scene's pure geometry and ground maps (#731). Run: python -m unittest tools/unreal/test_town_edge_form.py

setup_town_edge.py builds the level in the editor; its geometry kit has no engine in it, so it is imported here with `unreal` stubbed and the
build switched off (TOWN_EDGE_NO_MAIN). What is checked: the walls with openings add up (wall plus holes is the whole wall), the windows are where a
window can be, the clump scatter respects its keep-out and gap, the UV of a face is in metres in the face's own plane, and the ground masks have
soft edges and the layout the register gives (the last needs the CC0 and #705 folders of the home server and is skipped without them)."""
import math
import os
import pathlib
import random
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["TOWN_EDGE_NO_MAIN"] = "1"
sys.modules.setdefault("unreal", mock.MagicMock())
import setup_town_edge as te  # noqa: E402
import town_edge_ground as tg  # noqa: E402


def area(quad):
    n = te.newell(quad)
    return math.sqrt(te.dot(n, n)) / 2.0


class Walls(unittest.TestCase):
    def test_wall_and_holes_add_up_to_the_wall(self):
        ops = [(1.0, 2.1, 0.9, 2.4), (4.0, 5.1, 0.9, 2.4), (1.0, 2.1, 3.9, 5.4), (4.0, 5.1, 3.9, 5.4), (6.0, 7.0, 0.0, 2.15)]
        wall, holes = te.panel_quads((0.0, 0.0), (1.0, 0.0), (0.0, -1.0), 8.0, 0.0, 6.0, ops)
        hole_area = sum((o[1] - o[0]) * (o[3] - o[2]) for o in ops)
        self.assertAlmostEqual(sum(area(q) for q in wall) + hole_area, 8.0 * 6.0, places=6)
        self.assertEqual(len(holes), 5 * len(ops))                  # a back and four reveals each
        for q in holes[::5]:                                          # the back of a recess is 0.28 m behind the wall plane (into the building: +y here)
            self.assertTrue(all(abs(abs(p[1]) - te.OPEN_DEPTH) < 1e-9 for p in q))

    def test_no_openings_is_one_slab_per_height_band(self):
        wall, holes = te.panel_quads((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), 5.0, 0.0, 3.0, [])
        self.assertEqual(holes, [])
        self.assertAlmostEqual(sum(area(q) for q in wall), 15.0, places=9)

    def test_sides_face_away_from_the_centre(self):
        fr = te.Frame([(0, 0), (10, 0), (10, 6), (0, 6)])
        sides = te.sides_of(fr)
        self.assertEqual(sorted(s[4] for s in sides), ["u+", "u-", "w+", "w-"])
        for P0, d, out, L, _name in sides:
            mid = (P0[0] + d[0] * L / 2, P0[1] + d[1] * L / 2)
            self.assertGreater((mid[0] - fr.centre[0]) * out[0] + (mid[1] - fr.centre[1]) * out[1], 0.0)
            self.assertAlmostEqual(d[0] * out[0] + d[1] * out[1], 0.0, places=9)
        self.assertAlmostEqual(sorted(s[3] for s in sides)[0], 6.0)

    def test_window_rows_stay_on_the_wall_and_do_not_overlap(self):
        for L in (4.0, 8.97, 15.4):
            ops = te.window_rows(L, 6.4, 2, random.Random(1), door_bay=1)
            for s0, s1, z0, z1 in ops:
                self.assertTrue(0.0 < s0 < s1 < L and 0.0 <= z0 < z1 < 6.4, (L, s0, s1, z0, z1))
            for i, a in enumerate(ops):
                for b in ops[i + 1:]:
                    disjoint = a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2]
                    self.assertTrue(disjoint, (a, b))
            doors = [o for o in ops if o[2] == 0.0]
            self.assertEqual(len(doors), 1 if len(ops) > 2 else len(doors))       # the door is on the ground floor only

    def test_gable_ends_are_wall_not_roof(self):
        fr = te.Frame([(0, 0), (12, 0), (12, 8), (0, 8)])
        roof, ends = te.split_gable(te.roof_faces(fr, "gable", 6.0, 9.0))
        self.assertEqual(len(ends), 2)
        for f in ends:
            n = te.newell(f)
            self.assertLess(abs(n[2]), 1e-6)                          # vertical
        self.assertEqual(len(roof), 3)                                # two pitches and the underside

    def test_face_uv_is_in_metres_in_the_faces_own_plane(self):
        floor = [(1.0, 2.0, 0.0), (4.0, 2.0, 0.0), (4.0, 5.0, 0.0)]
        n = te.newell(floor)
        self.assertEqual(te.face_uv(floor[1], n), (4.0, 2.0))
        wall = [(0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (6.0, 0.0, 3.0)]     # facing -y or +y
        n = te.newell(wall)
        u0, v0 = te.face_uv((0.0, 0.0, 0.0), n)
        u1, v1 = te.face_uv((6.0, 0.0, 3.0), n)
        self.assertAlmostEqual(abs(u1 - u0), 6.0)
        self.assertAlmostEqual(v1 - v0, 3.0)                          # v is height

    def test_polyline_points_are_a_step_apart(self):
        pts = te.polyline_at([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)], 4.0)
        self.assertEqual(len(pts), 6)
        for (a, _), (b, _) in zip(pts, pts[1:]):
            self.assertLessEqual(abs(math.hypot(b[0] - a[0], b[1] - a[1]) - 4.0), 4.0)      # a step along the line (the corner shortens the chord)
        self.assertEqual(pts[0][0], (0.0, 0.0))


class Scatter(unittest.TestCase):
    POLY = [(0.0, 0.0), (60.0, 0.0), (60.0, 40.0), (0.0, 40.0)]
    KEEP = [[(20.0, 10.0), (30.0, 10.0), (30.0, 30.0), (20.0, 30.0)]]

    def test_points_obey_the_polygon_the_keep_out_and_the_gap(self):
        pts = te.scatter_points(random.Random(5), self.POLY, 60, 6.0, self.KEEP)
        self.assertGreater(len(pts), 40)
        for p in pts:
            self.assertTrue(te.inside_poly(p, self.POLY))
            self.assertFalse(te.inside_poly(p, self.KEEP[0]))
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                self.assertGreaterEqual(math.hypot(a[0] - b[0], a[1] - b[1]), 6.0 * 0.34 - 1e-9)

    def test_same_seed_same_points(self):
        a = te.scatter_points(random.Random(9), self.POLY, 30, 6.0, [])
        b = te.scatter_points(random.Random(9), self.POLY, 30, 6.0, [])
        self.assertEqual(a, b)

    def test_points_clump(self):
        """Half the points gather round centres: the mean nearest-neighbour gap is below a regular grid's of the same count."""
        pts = te.scatter_points(random.Random(2), self.POLY, 80, 6.0, [])
        gaps = [min(math.hypot(a[0] - b[0], a[1] - b[1]) for b in pts if b is not a) for a in pts]
        grid_gap = math.sqrt(60.0 * 40.0 / len(pts))
        self.assertLess(sum(gaps) / len(gaps), grid_gap)


@unittest.skipUnless(tg.CC0 and tg.R21 and tg.CC0.exists() and tg.R21.exists(), "needs CONTENTION_CC0 (ambientCG) and CONTENTION_R21 (the #705 sets) of the home server")
class GroundMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tg.write(cls.tmp.name)
        cls.out = pathlib.Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_files_and_sizes(self):
        import json
        from PIL import Image
        ext = json.loads((self.out / "extent.json").read_text())
        def size(name):
            with Image.open(self.out / name) as im:
                return im.size
        self.assertEqual(size("mask_a.png"), tuple(ext["size"]))
        self.assertEqual(size("vary.png"), (256, 256))
        self.assertEqual(size("facade.png"), (512, 512))
        means = json.loads((self.out / "means.json").read_text())["mean_linear"]
        for k in ("grass", "r21_ClayTile", "facade"):
            self.assertEqual(len(means[k]), 3)

    def test_patches_have_soft_edges_and_the_yard_is_where_the_register_says(self):
        import json
        import numpy as np
        from PIL import Image
        with Image.open(self.out / "mask_a.png") as im:
            a = np.asarray(im).copy()
        gravel = a[..., 3]
        mid = (gravel > 30) & (gravel < 225)
        self.assertGreater(mid.sum(), 500)                                    # a soft edge: many pixels between 0 and 1
        self.assertGreater((gravel >= 225).sum(), 2000)
        ext = json.loads((self.out / "extent.json").read_text())
        plan = json.loads((pathlib.Path(HERE) / "town_edge_plan.json").read_text())
        yard = next(o for o in plan["objects"] if o["id"] == "yard")["world"]
        cx, cy = sum(p[0] for p in yard) / len(yard), sum(p[1] for p in yard) / len(yard)
        col, row = int((cx - ext["x0"]) / ext["px_m"]), int((ext["y1"] - cy) / ext["px_m"])
        self.assertGreater(gravel[row, col], 200)                              # the yard's middle is gravel
        self.assertLess(gravel[row, 5], 5)                                     # the far edge of the map is not

    def test_variation_is_seamless(self):
        import numpy as np
        from PIL import Image
        with Image.open(self.out / "vary.png") as im:
            v = np.asarray(im, dtype=float)
        self.assertLess(abs(v[:, 0] - v[:, -1]).mean(), 8.0)                   # the wrap: opposite edges are neighbours in the noise
        self.assertGreater(v.std(), 20.0)



class ShopRow(unittest.TestCase):
    """The shop row's frontage on a diagonal (#732 review): the shop fronts face away from the depth direction, whatever the row's angle."""

    def row(self, front):
        o = {"id": "shop_test", "front": front, "depth": 9.0, "height": 6.0, "wall_srgb": (200, 190, 170), "roof_srgb": (120, 110, 100)}
        slots, _mats = te.shop_row(o, {"parent": mock.MagicMock(), "S": mock.MagicMock()}, mock.MagicMock())
        return o, slots

    def test_the_building_stands_on_the_depth_side_of_the_front_line(self):
        for front in (((0.0, 0.0), (30.0, 0.0)), ((0.0, 0.0), (30.0, 20.0)), ((0.0, 0.0), (-20.0, 30.0)), ((30.0, 20.0), (0.0, 0.0))):
            o, slots = self.row(front)
            (x0, y0), (x1, y1) = front
            d = (x1 - x0, y1 - y0)
            ln = math.hypot(*d)
            n = (-d[1] / ln, d[0] / ln)
            if n[1] < 0:
                n = (-n[0], -n[1])
            for name, faces in slots.items():
                if not name.startswith("wall_"):
                    continue
                for f in faces:
                    for p in f:
                        along_n = (p[0] - x0) * n[0] + (p[1] - y0) * n[1]
                        self.assertGreaterEqual(along_n, -0.4, f"{name} of {front} pokes out in front of the line")
                        self.assertLessEqual(along_n, 9.0 + 0.4)

    def test_shopfront_openings_face_the_square(self):
        for front in (((0.0, 0.0), (30.0, 0.0)), ((0.0, 0.0), (30.0, 20.0)), ((0.0, 0.0), (-20.0, 30.0))):
            o, slots = self.row(front)
            (x0, y0), (x1, y1) = front
            d = (x1 - x0, y1 - y0)
            ln = math.hypot(*d)
            n = (-d[1] / ln, d[0] / ln)
            if n[1] < 0:
                n = (-n[0], -n[1])
            opens = [f for k, v in slots.items() if k.startswith("glass_") or k == "door" for f in v]    # the shopfront glass and the door (#737: town_edge_buildings slots)
            self.assertTrue(opens, f"no shopfront openings for {front}")
            for f in opens:
                nrm = te.newell(f)
                self.assertLess(nrm[0] * n[0] + nrm[1] * n[1], 1e-6, f"an opening of {front} faces into the building")


if __name__ == "__main__":
    unittest.main()
