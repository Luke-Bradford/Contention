"""Tests for the parts of tools/art/pipeline that run without Blender (the compare sheet)."""
import json
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

PIPELINE = pathlib.Path(__file__).resolve().parent / "pipeline"
sys.path.insert(0, str(PIPELINE))
import blockplan  # noqa: E402
import compare_sheet  # noqa: E402
import handoff  # noqa: E402


class Stats(unittest.TestCase):
    def test_black_is_all_dark(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (0, 0, 0)))
        self.assertEqual((s["luminance"], s["saturation"], s["dark_share"]), (0.0, 0.0, 1.0))

    def test_grey_has_no_saturation_and_is_not_dark(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (128, 128, 128)))
        self.assertAlmostEqual(s["luminance"], 128 / 255, places=3)
        self.assertEqual((s["saturation"], s["dark_share"]), (0.0, 0.0))

    def test_pure_red_is_fully_saturated(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (255, 0, 0)))
        self.assertAlmostEqual(s["saturation"], 1.0, places=3)
        self.assertAlmostEqual(s["luminance"], 0.5, places=3)

    def test_half_dark_image(self):
        img = Image.new("RGB", (96, 54), (200, 200, 200))
        img.paste((0, 0, 0), (0, 0, 48, 54))
        self.assertAlmostEqual(compare_sheet.stats(img)["dark_share"], 0.5, places=2)


class Sheet(unittest.TestCase):
    def run_tool(self, tmp, crop):
        ref, shot, out = tmp / "ref.png", tmp / "shot.png", tmp / "out" / "sheet.png"
        Image.new("RGB", (200, 100), (40, 40, 40)).save(ref)
        Image.new("RGB", (320, 180), (120, 110, 100)).save(shot)
        cmd = [sys.executable, str(PIPELINE / "compare_sheet.py"), "--ref", str(ref), "--render", str(shot),
               "--out", str(out)] + (["--crop", crop] if crop else [])
        return subprocess.run(cmd, capture_output=True, text=True), out

    def test_sheet_is_reference_then_render_at_one_height(self):
        with tempfile.TemporaryDirectory() as d:
            done, out = self.run_tool(pathlib.Path(d), "0,0,100,100")
            self.assertEqual(done.returncode, 0, done.stderr)
            with Image.open(out) as sheet:
                # cropped reference is square (540 wide), the 16:9 render is 960 wide, 8 px between them
                self.assertEqual(sheet.size, (540 + 8 + 960, compare_sheet.HEIGHT + 44))

    def test_crop_outside_the_reference_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            done, out = self.run_tool(pathlib.Path(d), "0,0,400,100")
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("--crop", done.stderr)
            self.assertFalse(out.exists())


class Arguments(unittest.TestCase):
    def test_place_is_three_finite_numbers(self):
        self.assertEqual(handoff.parse_place("-42,78,0"), {"x": -42.0, "y": 78.0, "yaw_deg": 0.0})
        self.assertEqual(handoff.parse_place("1.5,-2,90")["yaw_deg"], 90.0)

    def test_empty_place_means_no_placement(self):
        self.assertIsNone(handoff.parse_place(""))

    def test_place_with_the_wrong_count_is_refused(self):
        for bad in ("1,2", "1,2,3,4", "1"):
            with self.assertRaises(SystemExit, msg=bad):
                handoff.parse_place(bad)

    def test_place_that_is_not_finite_or_not_a_number_is_refused(self):
        for bad in ("nan,inf,0", "1,2,inf", "1e999,0,0", "a,b,c", "1,,3"):
            with self.assertRaises(SystemExit, msg=bad):
                handoff.parse_place(bad)

    def test_id_is_ascii_letters_digits_underscore(self):
        self.assertEqual(handoff.check_id("panel_block_a2"), "panel_block_a2")
        for bad in ("", "a/b", "..", "a b", "ünï", "a-b", "a.b"):
            with self.assertRaises(SystemExit, msg=bad):
                handoff.check_id(bad)


class Manifest(unittest.TestCase):
    def test_new_manifest_then_replace_and_append(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            handoff.update_manifest(root, {"id": "a", "mesh": "a/a.fbx"})
            handoff.update_manifest(root, {"id": "b", "mesh": "b/b.fbx"})
            path = handoff.update_manifest(root, {"id": "a", "mesh": "a/a2.fbx"})
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], 1)
            self.assertEqual([(e["id"], e["mesh"]) for e in data["assets"]], [("b", "b/b.fbx"), ("a", "a/a2.fbx")])
            self.assertEqual([p.name for p in root.iterdir()], ["manifest.json"])   # no temp file left behind

    def test_non_finite_value_is_refused_and_the_old_manifest_survives(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            path = handoff.update_manifest(root, {"id": "a", "mesh": "a/a.fbx"})
            before = path.read_text(encoding="utf-8")
            with self.assertRaises(ValueError):
                handoff.update_manifest(root, {"id": "b", "size_m": [float("nan")]})
            self.assertEqual(path.read_text(encoding="utf-8"), before)


class CollapseProfile(unittest.TestCase):
    def test_no_collapse_keeps_every_storey(self):
        self.assertEqual(blockplan.collapse_profile(6, 9, 0, random.Random(1)), [9] * 6)

    def test_collapsed_bays_are_the_last_ones_and_each_keeps_one_and_loses_one(self):
        for seed in range(50):
            keep = blockplan.collapse_profile(14, 9, 3, random.Random(seed))
            self.assertEqual(keep[:11], [9] * 11, seed)
            for k in keep[11:]:
                self.assertTrue(1 <= k <= 8, (seed, keep))

    def test_the_corner_bay_is_never_taller_than_the_bay_three_in(self):
        for seed in range(50):
            keep = blockplan.collapse_profile(14, 9, 3, random.Random(seed))
            self.assertLessEqual(keep[-1], keep[-3], (seed, keep))

    def test_the_first_bay_never_collapses(self):
        self.assertEqual(blockplan.collapse_profile(3, 9, 10, random.Random(2))[0], 9)
        self.assertEqual(blockplan.collapse_profile(1, 9, 5, random.Random(2)), [9])

    def test_one_storey_block_cannot_collapse(self):
        self.assertEqual(blockplan.collapse_profile(4, 1, 2, random.Random(3)), [1, 1, 1, 1])

    def test_same_seed_same_profile(self):
        self.assertEqual(blockplan.collapse_profile(14, 9, 3, random.Random(7)),
                         blockplan.collapse_profile(14, 9, 3, random.Random(7)))

    def test_bad_sizes_are_refused(self):
        for args in ((0, 9, 1), (4, 0, 1), (4, 9, -1)):
            with self.assertRaises(ValueError, msg=args):
                blockplan.collapse_profile(*args, random.Random(1))


class Patches(unittest.TestCase):
    def share_gone(self, share, seed=4, bias=0.0):
        gone = blockplan.patches(random.Random(seed), share)
        n = 80
        return sum(gone(i * 0.4, j * 0.4, bias) for i in range(n) for j in range(n)) / (n * n)

    def test_zero_share_leaves_everything(self):
        self.assertEqual(self.share_gone(0.0), 0.0)
        self.assertEqual(self.share_gone(0.0, bias=0.5), 0.0)

    def test_more_share_means_more_holes(self):
        low, mid, high = (self.share_gone(s) for s in (0.1, 0.3, 0.6))
        self.assertLess(low, mid)
        self.assertLess(mid, high)

    def test_the_share_gone_is_near_the_share_asked_for(self):
        for seed in range(8):
            self.assertAlmostEqual(self.share_gone(0.3, seed), 0.3, delta=0.15, msg=seed)

    def test_bias_adds_holes(self):
        self.assertGreater(self.share_gone(0.2, bias=0.2), self.share_gone(0.2))

    def test_holes_come_in_patches_not_single_cells(self):
        gone = blockplan.patches(random.Random(4), 0.3)
        lonely = total = 0
        for i in range(1, 60):
            for j in range(1, 60):
                if gone(i * 0.4, j * 0.4):
                    total += 1
                    lonely += not any(gone((i + a) * 0.4, (j + c) * 0.4) for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        self.assertGreater(total, 0)
        self.assertLess(lonely / total, 0.05)

    def test_same_seed_same_field(self):
        a, c = blockplan.patches(random.Random(9), 0.4), blockplan.patches(random.Random(9), 0.4)
        self.assertEqual([a(i * 0.7, i * 0.3) for i in range(50)], [c(i * 0.7, i * 0.3) for i in range(50)])

    def test_share_out_of_range_is_refused(self):
        for bad in (-0.1, 0.95):
            with self.assertRaises(ValueError, msg=bad):
                blockplan.patches(random.Random(1), bad)

    def test_share_holds_far_from_the_origin(self):
        # the kits offset each facade by hundreds of metres to give it its own part of the field
        for offset in (100.0, 300.0, -300.0):
            gone = blockplan.patches(random.Random(4), 0.3)
            n = 80
            got = sum(gone(offset + i * 0.2, j * 0.2) for i in range(n) for j in range(n)) / (n * n)
            self.assertAlmostEqual(got, 0.3, delta=0.2, msg=offset)

    def test_bias_cannot_strip_a_surface_bare(self):
        gone = blockplan.patches(random.Random(4), 0.9)
        n = 80
        got = sum(gone(i * 0.4, j * 0.4, 5.0) for i in range(n) for j in range(n)) / (n * n)
        self.assertLess(got, 1.0)


class SkinTopology(unittest.TestCase):
    def edges(self, quads):
        count = {}
        for q in quads:
            for k in range(4):
                e = frozenset((q[k], q[(k + 1) % 4]))
                count[e] = count.get(e, 0) + 1
        return count

    def test_one_cell_is_a_closed_box(self):
        quads = blockplan.sheet_quads({(0, 0)})
        self.assertEqual(len(quads), 6)
        self.assertEqual(set(self.edges(quads).values()), {2})

    def test_every_edge_of_a_holed_skin_has_exactly_two_faces(self):
        for seed in range(6):
            gone = blockplan.patches(random.Random(seed), 0.35)
            cells = blockplan.solid_cells(40, 30, lambda i, j: not gone(i * 0.2, j * 0.2))
            self.assertTrue(cells, seed)
            self.assertEqual(set(self.edges(blockplan.sheet_quads(cells)).values()), {2}, seed)

    def test_no_face_is_made_twice(self):
        quads = blockplan.sheet_quads(blockplan.solid_cells(12, 9, lambda i, j: (i * 7 + j * 3) % 5 != 0))
        self.assertEqual(len({frozenset(q) for q in quads}), len(quads))

    def test_cells_touching_only_at_a_corner_are_separated(self):
        cells = blockplan.solid_cells(2, 2, lambda i, j: (i, j) in ((0, 0), (1, 1)))
        self.assertEqual(len(cells), 1)
        checker = blockplan.solid_cells(8, 8, lambda i, j: (i + j) % 2 == 0)
        for i, j in checker:
            for di in (1, -1):
                if (i + di, j + 1) in checker:
                    self.assertTrue((i + di, j) in checker or (i, j + 1) in checker)

    def test_a_full_grid_is_kept_whole(self):
        self.assertEqual(len(blockplan.solid_cells(5, 4, lambda i, j: True)), 20)

    def test_sizes_are_checked(self):
        for nu, nv in ((0, 3), (3, 0), (1000, 1000)):
            with self.assertRaises(ValueError, msg=(nu, nv)):
                blockplan.solid_cells(nu, nv, lambda i, j: True)


class AoFloor(unittest.TestCase):
    def test_open_stays_open_and_black_becomes_the_floor(self):
        self.assertEqual(handoff.ao_floor(1.0), 1.0)
        self.assertEqual(handoff.ao_floor(0.0), handoff.AO_FLOOR)
        self.assertAlmostEqual(handoff.ao_floor(0.5, 0.2), 0.6)

    def test_order_is_kept(self):
        values = [handoff.ao_floor(v / 10) for v in range(11)]
        self.assertEqual(values, sorted(values))

    def test_bad_floor_is_refused(self):
        for bad in (-0.1, 1.0, 2.0):
            with self.assertRaises(ValueError, msg=bad):
                handoff.ao_floor(0.5, bad)


if __name__ == "__main__":
    unittest.main()
