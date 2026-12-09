"""Tests for the parts of tools/art/pipeline that run without Blender (compare sheet, plans, hand-off)."""
import hashlib
import json
import math
import pathlib
import random
import subprocess
import sys
import tempfile
import time
import unittest

from PIL import Image

PIPELINE = pathlib.Path(__file__).resolve().parent / "pipeline"
LOCK = "manifest.json.lock"   # handoff.manifest_lock leaves its (empty) file in place
sys.path.insert(0, str(PIPELINE))
import blockplan  # noqa: E402
import compare_sheet  # noqa: E402
import handoff  # noqa: E402
import kitbatch  # noqa: E402
import propplan  # noqa: E402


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
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["manifest.json", LOCK])   # no temp file left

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


def edge_counts(faces):
    count = {}
    for f in faces:
        for k in range(len(f)):
            e = frozenset((f[k], f[(k + 1) % len(f)]))
            count[e] = count.get(e, 0) + 1
    return count


class Places(unittest.TestCase):
    def test_several_places_are_split_on_semicolons(self):
        self.assertEqual(handoff.parse_places("1,2,3;-4,5.5,90"),
                         [{"x": 1.0, "y": 2.0, "yaw_deg": 3.0}, {"x": -4.0, "y": 5.5, "yaw_deg": 90.0}])

    def test_no_text_means_no_places(self):
        self.assertEqual(handoff.parse_places(""), [])

    def test_an_empty_or_bad_part_is_refused(self):
        for bad in ("1,2,3;", ";1,2,3", "1,2,3;;4,5,6", "1,2,3;4,5", "1,2,3;a,b,c", "1,2,3;nan,0,0"):
            with self.assertRaises(SystemExit, msg=bad):
                handoff.parse_places(bad)

    def test_too_many_places_are_refused(self):
        handoff.parse_places(";".join(["1,2,3"] * handoff.MAX_PLACES))
        with self.assertRaises(SystemExit):
            handoff.parse_places(";".join(["1,2,3"] * (handoff.MAX_PLACES + 1)))


class ManifestLock(unittest.TestCase):
    HOLD = ("import sys, time, pathlib; sys.path.insert(0, sys.argv[1]); import handoff\n"
            "root = pathlib.Path(sys.argv[2])\n"
            "with handoff.manifest_lock(root):\n"
            "    (root / 'held').write_text('')\n"
            "    time.sleep(120)\n")

    def short_wait(self):
        wait, handoff.LOCK_WAIT_S = handoff.LOCK_WAIT_S, 0.5
        self.addCleanup(setattr, handoff, "LOCK_WAIT_S", wait)

    def test_a_writer_waits_for_the_lock_and_gives_up_without_touching_the_manifest(self):
        self.short_wait()
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            with handoff.manifest_lock(root):
                with self.assertRaises(TimeoutError):
                    handoff.update_manifest(root, {"id": "a"})
            self.assertFalse((root / "manifest.json").exists())
            handoff.update_manifest(root, {"id": "a"})   # released at the end of the block
            self.assertTrue((root / "manifest.json").exists())

    def test_an_error_that_is_not_another_writer_is_raised_at_once_not_waited_out(self):
        busy, handoff.LOCK_BUSY = handoff.LOCK_BUSY, ()   # so the held lock below counts as some other error
        self.addCleanup(setattr, handoff, "LOCK_BUSY", busy)
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            with handoff.manifest_lock(root):
                started = time.monotonic()
                with self.assertRaises(OSError) as caught:
                    handoff.update_manifest(root, {"id": "a"})
                self.assertNotIsInstance(caught.exception, TimeoutError)
                self.assertLess(time.monotonic() - started, 5.0)   # LOCK_WAIT_S is 60

    def test_the_lock_of_a_run_that_was_killed_holds_nobody_up(self):
        self.short_wait()
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            holder = subprocess.Popen([sys.executable, "-c", self.HOLD, str(PIPELINE), str(root)])
            try:
                for _ in range(200):
                    if (root / "held").exists():
                        break
                    time.sleep(0.05)
                self.assertTrue((root / "held").exists(), "the other process never took the lock")
                with self.assertRaises(TimeoutError):
                    handoff.update_manifest(root, {"id": "a"})
            finally:
                holder.kill()
                holder.wait()
            handoff.update_manifest(root, {"id": "a"})
            self.assertEqual(json.loads((root / "manifest.json").read_text(encoding="utf-8"))["assets"], [{"id": "a"}])

    def test_writers_in_several_processes_all_land_their_entries(self):
        write = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import handoff\n"
                 "for n in range(10):\n"
                 "    handoff.update_manifest(pathlib.Path(sys.argv[2]), {'id': sys.argv[3] + str(n)})\n")
        with tempfile.TemporaryDirectory() as d:
            writers = [subprocess.Popen([sys.executable, "-c", write, str(PIPELINE), d, name]) for name in "abcd"]
            self.assertEqual([w.wait() for w in writers], [0, 0, 0, 0])
            data = json.loads((pathlib.Path(d) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(a["id"] for a in data["assets"]), sorted(c + str(n) for c in "abcd" for n in range(10)))


class Publish(unittest.TestCase):
    def stage(self, root, asset_id):
        folder = root / asset_id
        folder.mkdir(parents=True)
        names = [f"{asset_id}.fbx", "bc.png", "n.png", "orm.png"]
        for n in names:
            (folder / n).write_bytes(b"file " + n.encode())
        (folder / "masks_aeg.png").write_bytes(b"not in the checksum list, still copied")
        entry = {"id": asset_id, "mesh": f"{asset_id}/{names[0]}", "lods": [],
                 "textures": {"base_color": f"{asset_id}/bc.png", "normal": f"{asset_id}/n.png",
                              "orm": f"{asset_id}/orm.png"},
                 "sha256": {f"{asset_id}/{n}": hashlib.sha256((folder / n).read_bytes()).hexdigest() for n in names}}
        handoff.update_manifest(root, entry)
        return entry

    def test_staged_assets_are_copied_and_listed(self):
        with tempfile.TemporaryDirectory() as d:
            staging, out = pathlib.Path(d) / "staging", pathlib.Path(d) / "out"
            self.stage(staging, "wall_a")
            self.stage(staging, "wall_b")
            self.assertEqual(handoff.publish(staging, out, ["wall_a", "wall_b"]), ["wall_a", "wall_b"])
            data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([a["id"] for a in data["assets"]], ["wall_a", "wall_b"])
            self.assertTrue((out / "wall_a" / "masks_aeg.png").is_file())
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["manifest.json", LOCK, "wall_a", "wall_b"])

    def test_a_republish_replaces_the_folder_and_keeps_other_assets(self):
        with tempfile.TemporaryDirectory() as d:
            staging, out = pathlib.Path(d) / "staging", pathlib.Path(d) / "out"
            self.stage(staging, "wall_a")
            out.mkdir()
            handoff.update_manifest(out, {"id": "house", "mesh": "house/house.fbx"})
            handoff.publish(staging, out, ["wall_a"])
            (out / "wall_a" / "left_over.txt").write_text("from the last version", encoding="utf-8")
            handoff.publish(staging, out, ["wall_a"])
            self.assertFalse((out / "wall_a" / "left_over.txt").exists())
            data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([a["id"] for a in data["assets"]], ["house", "wall_a"])
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["manifest.json", LOCK, "wall_a"])

    def test_one_bad_asset_stops_all_of_them_before_anything_is_copied(self):
        with tempfile.TemporaryDirectory() as d:
            staging, out = pathlib.Path(d) / "staging", pathlib.Path(d) / "out"
            self.stage(staging, "wall_a")
            self.stage(staging, "wall_b")
            (staging / "wall_b" / "bc.png").write_bytes(b"changed after the checksum was taken")
            with self.assertRaises(handoff.PublishError) as caught:
                handoff.publish(staging, out, ["wall_a", "wall_b"])
            self.assertIn("checksum", str(caught.exception))
            self.assertFalse(out.exists())

    def test_what_makes_a_staged_asset_unfit(self):
        with tempfile.TemporaryDirectory() as d:
            staging = pathlib.Path(d)
            entry = self.stage(staging, "wall_a")
            handoff.staged_entry(staging, "wall_a")
            with self.assertRaises(handoff.PublishError, msg="not staged"):
                handoff.staged_entry(staging, "wall_z")
            with self.assertRaises(handoff.PublishError, msg="upper case id"):
                handoff.staged_entry(staging, "Wall_A")
            sums = entry["sha256"]
            for change, why in (({"sha256": {**sums, "wall_a/../manifest.json": "0"}}, "leaves its folder"),
                                ({"sha256": {**sums, "other/bc.png": "0"}}, "another asset's folder"),
                                ({"sha256": {k: v for k, v in sums.items() if not k.endswith("bc.png")}},
                                 "a texture without a checksum"),
                                ({"sha256": "abc"}, "sha256 not an object"),
                                ({"layers_manifest": "wall_a/wall_a.json"}, "a layers manifest that is not there"),
                                ({"layers_manifest": "../other.json"}, "a layers manifest outside the folder"),
                                ({"textures": None}, "no textures")):
                handoff.update_manifest(staging, {**entry, **change})
                with self.assertRaises(handoff.PublishError, msg=why):
                    handoff.staged_entry(staging, "wall_a")
            handoff.update_manifest(staging, entry)
            (staging / "wall_a" / "n.png").unlink()
            with self.assertRaises(handoff.PublishError, msg="missing file"):
                handoff.staged_entry(staging, "wall_a")

    def test_a_stop_in_the_second_stage_says_what_was_and_was_not_published(self):
        with tempfile.TemporaryDirectory() as d:
            staging, out = pathlib.Path(d) / "staging", pathlib.Path(d) / "out"
            for name in ("wall_a", "wall_b", "wall_c"):
                self.stage(staging, name)
            real, calls = handoff.update_manifest, []

            def fails_on_the_second(root, entry):
                calls.append(entry["id"])
                if len(calls) == 2:
                    raise OSError("disk full")
                return real(root, entry)
            handoff.update_manifest = fails_on_the_second
            self.addCleanup(setattr, handoff, "update_manifest", real)
            with self.assertRaises(handoff.PublishError) as caught:
                handoff.publish(staging, out, ["wall_a", "wall_b", "wall_c"])
            text = str(caught.exception)
            self.assertIn("stopped at wall_b", text)
            self.assertIn("published before it: wall_a", text)
            self.assertIn("not published: wall_b, wall_c", text)
            data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([a["id"] for a in data["assets"]], ["wall_a"])

    def test_an_entry_a_manifest_cannot_hold_is_refused_before_anything_is_copied(self):
        with tempfile.TemporaryDirectory() as d:
            staging, out = pathlib.Path(d) / "staging", pathlib.Path(d) / "out"
            entry = self.stage(staging, "wall_a")
            bad = {"version": 1, "assets": [{**entry, "size_m": [float("nan"), 1.0, 1.0]}]}
            (staging / "manifest.json").write_text(json.dumps(bad), encoding="utf-8")   # NaN, as a broken kit might
            with self.assertRaises(handoff.PublishError) as caught:
                handoff.publish(staging, out, ["wall_a"])
            self.assertIn("cannot be written", str(caught.exception))
            self.assertFalse(out.exists())

    def test_an_id_listed_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            staging = pathlib.Path(d)
            self.stage(staging, "wall_a")
            with self.assertRaises(handoff.PublishError):
                handoff.publish(staging, staging / "out", ["wall_a", "wall_a"])


class Batch(unittest.TestCase):
    GOOD = {"mask_size": 2048, "assets": [{"id": "barrier_a", "kit": "street_props_kit.py",
                                           "args": ["--kind", "barrier", "--damage", "0.5"],
                                           "place": [[0.6, 33, -2.0]]}]}

    def load(self, data):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "batch.json"
            path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
            return kitbatch.load(path)

    def changed(self, **keys):
        return {**self.GOOD, "assets": [{**self.GOOD["assets"][0], **keys}]}

    def test_a_good_batch_loads(self):
        batch = self.load(self.GOOD)
        self.assertEqual(batch["mask_size"], 2048)
        self.assertEqual(batch["assets"][0]["place"], [[0.6, 33.0, -2.0]])
        self.assertEqual(batch["assets"][0]["mask_size"], 2048)   # the batch's, when the asset names none

    def test_an_asset_may_have_its_own_mask_size(self):
        self.assertEqual(self.load(self.changed(mask_size=1024))["assets"][0]["mask_size"], 1024)

    def test_a_negative_number_is_still_an_argument(self):
        self.assertEqual(self.load(self.changed(args=["--offset", "-1.5"]))["assets"][0]["args"][1], "-1.5")

    def test_a_kit_flag_that_only_starts_like_an_owned_one_is_allowed(self):
        self.assertEqual(self.load(self.changed(args=["--count", "3", "--outline"]))["assets"][0]["args"][2], "--outline")

    def test_the_street_batch_in_the_repo_is_valid(self):
        batch = kitbatch.load(PIPELINE / "street_props.json")
        self.assertGreaterEqual(len(batch["assets"]), 8)

    def test_place_is_optional(self):
        data = self.changed()
        del data["assets"][0]["place"]
        self.assertEqual(self.load(data)["assets"][0]["place"], [])

    def test_bad_batches_are_refused(self):
        bad = [
            ("not json", "{"),
            ("no assets", {"assets": []}),
            ("mask size", {**self.GOOD, "mask_size": 3000}),
            ("an asset's mask size", self.changed(mask_size=100)),
            ("a mask size that is true", self.changed(mask_size=True)),
            ("upper-case id", self.changed(id="Barrier")),
            ("id with a path", self.changed(id="a/b")),
            ("kit outside the folder", self.changed(kit="../evil_kit.py")),
            ("kit that is not there", self.changed(kit="missing_kit.py")),
            ("kit that is not a kit", self.changed(kit="handoff.py")),
            ("an argument that is a path", self.changed(args=["--kind", "C:/x"])),
            ("an argument with a space", self.changed(args=["--kind barrier"])),
            ("an argument kitbatch owns", self.changed(args=["--out", "x"])),
            ("an owned argument with =", self.changed(args=["--id=x"])),
            ("an abbreviated owned argument", self.changed(args=["--ou", "x"])),
            ("another abbreviation", self.changed(args=["--pre", "x"])),
            ("a short option", self.changed(args=["-o", "x"])),
            ("a place of two numbers", self.changed(place=[[1, 2]])),
            ("a place of text", self.changed(place=[["1", "2", "3"]])),
            ("a place of booleans", self.changed(place=[[True, 2, 3]])),
            ("a place that is not finite", '{"assets": [{"id": "a", "kit": "street_props_kit.py", '
                                           '"place": [[1, 2, Infinity]]}]}'),
            ("the same id twice", {**self.GOOD, "assets": self.GOOD["assets"] * 2}),
        ]
        for why, data in bad:
            with self.assertRaises(kitbatch.BatchError, msg=why):
                self.load(data)

    def test_the_command_is_a_list_with_every_place_in_one_argument(self):
        asset = {"id": "barrier_a", "kit": "street_props_kit.py", "args": ["--kind", "barrier"], "mask_size": 2048,
                 "place": [[0.5, 33.0, -2.0], [1.0, 2.0, 3.0]]}
        cmd = kitbatch.command("blender", asset, pathlib.Path("S"), pathlib.Path("P"), False)
        self.assertEqual(cmd[cmd.index("--mask-size") + 1], "2048")
        self.assertEqual(cmd[:4], ["blender", "-b", "--python-exit-code", "1"])
        place = "--place=0.5,33.0,-2.0;1.0,2.0,3.0"
        self.assertIn(place, cmd)
        self.assertEqual(handoff.parse_places(place.split("=", 1)[1])[1], {"x": 1.0, "y": 2.0, "yaw_deg": 3.0})
        self.assertNotIn("--no-bake", cmd)
        self.assertEqual(cmd[cmd.index("--preview") + 1], "P")

    def test_no_place_no_preview_and_no_bake(self):
        asset = {"id": "a", "kit": "street_props_kit.py", "args": [], "mask_size": 1024, "place": []}
        cmd = kitbatch.command("blender", asset, pathlib.Path("S"), None, True)
        self.assertFalse(any(c.startswith("--place") or c == "--preview" for c in cmd))
        self.assertEqual(cmd[-1], "--no-bake")


class LoftTopology(unittest.TestCase):
    def test_every_edge_of_a_loft_has_exactly_two_faces(self):
        for rings, points in ((2, 3), (2, 8), (61, 8), (5, 3)):
            faces = propplan.loft_faces(rings, points)
            self.assertEqual(len(faces), (rings - 1) * points + 2, (rings, points))
            self.assertEqual(set(edge_counts(faces).values()), {2}, (rings, points))

    def test_too_small_a_loft_is_refused(self):
        for rings, points in ((1, 8), (2, 2), (0, 0)):
            with self.assertRaises(ValueError, msg=(rings, points)):
                propplan.loft_faces(rings, points)


class Barrier(unittest.TestCase):
    def test_rings_run_the_whole_length_in_rising_steps(self):
        rings, _ = propplan.barrier_rings(3.0, random.Random(1), 0.5)
        xs = [x for x, _ in rings]
        self.assertEqual((xs[0], xs[-1]), (0.0, 3.0))
        self.assertTrue(all(0.0 < b - a <= propplan.BARRIER_STEP + 1e-9 for a, b in zip(xs, xs[1:])))
        self.assertTrue(all(len(pts) == len(propplan.BARRIER_PROFILE) for _, pts in rings))

    def test_no_damage_is_the_whole_profile_away_from_the_slots(self):
        rings, chips = propplan.barrier_rings(3.0, random.Random(1), 0.0)
        self.assertEqual(chips, [])
        self.assertEqual(rings[0][1], propplan.BARRIER_PROFILE)
        self.assertEqual(rings[len(rings) // 2][1], propplan.BARRIER_PROFILE)

    def test_the_base_is_raised_under_both_lifting_slots_only(self):
        rings, _ = propplan.barrier_rings(3.0, random.Random(1), 0.0)
        raised = [x for x, pts in rings if pts[0][1] > 0.0]
        a, b = propplan.BARRIER_SLOT
        for x in raised:
            self.assertTrue(a < x < b or 3.0 - b < x < 3.0 - a, x)
        self.assertTrue(any(x < 1.5 for x in raised) and any(x > 1.5 for x in raised))
        for x, pts in rings:
            if x in raised:
                self.assertEqual(pts[0][1], propplan.SLOT_HEIGHT)

    def test_a_chip_only_removes_concrete(self):
        top = propplan.BARRIER_PROFILE[4][1]
        for seed in range(30):
            rings, chips = propplan.barrier_rings(3.0, random.Random(seed), 1.0)
            self.assertEqual(len(chips), 10)
            for x, pts in rings:
                for (y, z), (by, _) in zip(pts, propplan.BARRIER_PROFILE):
                    self.assertGreaterEqual(z, 0.0, (seed, x))
                    self.assertLessEqual(z, top, (seed, x))
                    self.assertLessEqual(abs(y), abs(by) + 1e-9, (seed, x))
                    self.assertGreater(y * by, 0.0, (seed, x))   # never across the centre line

    def test_damage_chips_something(self):
        whole, _ = propplan.barrier_rings(3.0, random.Random(4), 0.0)
        chipped, chips = propplan.barrier_rings(3.0, random.Random(4), 0.8)
        self.assertNotEqual(whole, chipped)
        self.assertTrue(all(kind in propplan.CHIP_KINDS for _, kind, _ in chips))

    def test_same_seed_same_barrier(self):
        self.assertEqual(propplan.barrier_rings(3.0, random.Random(6), 0.7),
                         propplan.barrier_rings(3.0, random.Random(6), 0.7))

    def test_bad_sizes_are_refused(self):
        for length, damage in ((1.0, 0.5), (7.0, 0.5), (3.0, -0.1), (3.0, 1.1)):
            with self.assertRaises(ValueError, msg=(length, damage)):
                propplan.barrier_rings(length, random.Random(1), damage)


class YardWall(unittest.TestCase):
    def test_no_damage_leaves_every_panel_whole(self):
        self.assertEqual(propplan.wall_states(11, random.Random(1), 0.0), ["whole"] * 11)

    def test_the_end_panels_always_stand(self):
        for seed in range(60):
            states = propplan.wall_states(11, random.Random(seed), 1.0)
            self.assertIn(states[0], ("whole", "lean"), seed)
            self.assertIn(states[-1], ("whole", "lean"), seed)
            self.assertTrue(all(s in propplan.PANEL_STATES for s in states), seed)

    def test_any_damage_damages_at_least_one_panel(self):
        for seed in range(30):
            self.assertNotEqual(propplan.wall_states(3, random.Random(seed), 0.01)[1], "whole", seed)

    def test_more_damage_damages_more_panels(self):
        def damaged(d):
            return sum(s != "whole" for seed in range(20)
                       for s in propplan.wall_states(15, random.Random(seed), d)[1:-1])
        self.assertLess(damaged(0.1), damaged(0.4))
        self.assertLess(damaged(0.4), damaged(0.9))

    def test_never_three_panels_in_a_row_gone(self):
        for seed in range(200):
            states = propplan.wall_states(12, random.Random(seed), 1.0)
            for a, b, c in zip(states, states[1:], states[2:]):
                self.assertFalse(a in propplan.GONE and b in propplan.GONE and c in propplan.GONE, (seed, states))

    def test_same_seed_same_wall(self):
        self.assertEqual(propplan.wall_states(11, random.Random(3), 0.4),
                         propplan.wall_states(11, random.Random(3), 0.4))

    def test_bad_arguments_are_refused(self):
        for panels, damage in ((2, 0.5), (11, -0.1), (11, 1.5)):
            with self.assertRaises(ValueError, msg=(panels, damage)):
                propplan.wall_states(panels, random.Random(1), damage)

    def test_a_hole_keeps_the_rim_and_is_never_empty_or_everything(self):
        for seed in range(40):
            keep = propplan.hole_keep(18, 20, random.Random(seed))
            gone = [(i, j) for i in range(18) for j in range(20) if not keep(i, j)]
            self.assertTrue(gone, seed)
            self.assertLess(len(gone), 16 * 18, seed)
            self.assertTrue(all(0 < i < 17 and 0 < j < 19 for i, j in gone), seed)

    def test_a_hole_needs_room(self):
        with self.assertRaises(ValueError):
            propplan.hole_keep(4, 20, random.Random(1))

    def test_a_crack_wanders_one_cell_a_row_and_leaves_both_sides(self):
        for seed in range(40):
            line = propplan.crack_line(18, 20, random.Random(seed))
            self.assertEqual(len(line), 20)
            self.assertTrue(all(1 <= c <= 17 for c in line), seed)
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(line, line[1:])), seed)

    def test_a_crack_in_the_narrowest_panel(self):
        self.assertEqual(set(propplan.crack_line(3, 5, random.Random(1))) - {1, 2}, set())
        with self.assertRaises(ValueError):
            propplan.crack_line(2, 5, random.Random(1))


class Fences(unittest.TestCase):
    def test_no_slack_is_upright_whole_and_taut(self):
        plan = propplan.fence_plan(8, random.Random(1), 0.0)
        self.assertTrue(all(abs(a) == 0.0 and abs(c) == 0.0 for a, c in plan["posts"]))
        self.assertEqual(len(plan["posts"]), 9)
        self.assertTrue(all(b == {"state": "whole", "drop": 0.0, "belly": 0.0} for b in plan["bays"]))

    def test_a_slack_fence_of_three_bays_or_more_has_a_torn_or_missing_bay(self):
        for seed in range(60):
            plan = propplan.fence_plan(3, random.Random(seed), 0.05)
            self.assertTrue(any(b["state"] != "whole" for b in plan["bays"]), seed)
            self.assertTrue(all(b["state"] in propplan.BAY_STATES for b in plan["bays"]), seed)

    def test_the_end_posts_lean_least(self):
        limit = propplan.MAX_POST_LEAN * propplan.END_POST_SHARE
        for seed in range(40):
            posts = propplan.fence_plan(8, random.Random(seed), 1.0)["posts"]
            for _, across in (posts[0], posts[-1]):
                self.assertLessEqual(abs(across), limit + 1e-12, seed)
            self.assertTrue(all(abs(across) <= propplan.MAX_POST_LEAN for _, across in posts), seed)

    def test_fence_arguments_are_checked(self):
        for bays, slack in ((0, 0.5), (4, -0.1), (4, 1.1)):
            with self.assertRaises(ValueError, msg=(bays, slack)):
                propplan.fence_plan(bays, random.Random(1), slack)

    def test_diamond_wires_stay_inside_and_end_on_the_edge(self):
        w, h = 2.5, 1.6
        wires = propplan.diamond_wires(w, h, 0.08)
        self.assertGreater(len(wires), 40)

        def on_edge(p):
            return min(abs(p[0]), abs(p[0] - w), abs(p[1]), abs(p[1] - h)) < 1e-6
        for line in wires:
            self.assertGreaterEqual(len(line), 2)
            self.assertTrue(all(-1e-9 <= u <= w + 1e-9 and -1e-9 <= v <= h + 1e-9 for u, v in line))
            self.assertTrue(on_edge(line[0]) and on_edge(line[-1]), line)
            self.assertTrue(all(math.dist(a, b) > 1e-6 for a, b in zip(line, line[1:])))

    def test_diamond_wires_run_both_ways_at_45_degrees(self):
        slopes = set()
        for line in propplan.diamond_wires(2.5, 1.6, 0.08):
            (u0, v0), (u1, v1) = line[0], line[-1]
            slopes.add(round((v1 - v0) / (u1 - u0), 6))
        self.assertEqual(slopes, {1.0, -1.0})

    def test_a_finer_pitch_means_more_wire(self):
        self.assertGreater(len(propplan.diamond_wires(2.5, 1.6, 0.05)), len(propplan.diamond_wires(2.5, 1.6, 0.1)))

    def test_diamond_arguments_are_checked(self):
        for args in ((0, 1, 0.1), (1, 0, 0.1), (1, 1, 0), (100, 100, 0.01)):
            with self.assertRaises(ValueError, msg=args):
                propplan.diamond_wires(*args)

    def test_no_loss_keeps_every_board(self):
        self.assertEqual(propplan.picket_states(50, random.Random(1), 0.0), ["ok"] * 50)

    def test_the_share_of_boards_lost_is_near_the_loss_asked_for(self):
        for loss in (0.2, 0.5):
            states = [s for seed in range(20) for s in propplan.picket_states(100, random.Random(seed), loss)]
            self.assertTrue(all(s in propplan.PICKET_STATES for s in states))
            self.assertAlmostEqual(sum(s != "ok" for s in states) / len(states), loss, delta=0.12)

    def test_the_count_is_exact_and_arguments_are_checked(self):
        for count in (1, 2, 17):
            self.assertEqual(len(propplan.picket_states(count, random.Random(2), 0.9)), count)
        for count, loss in ((0, 0.5), (10, -0.1), (10, 0.95)):
            with self.assertRaises(ValueError, msg=(count, loss)):
                propplan.picket_states(count, random.Random(1), loss)


class Bounds(unittest.TestCase):
    def test_size_and_lowest_corner(self):
        size, lo = propplan.bounds_size([(0, 0, -0.5), (3, 1, 0.5), (1, -1, 0)])
        self.assertEqual(size, (3, 2, 1.0))
        self.assertEqual(lo, (0, -1, -0.5))

    def test_no_points_is_refused(self):
        with self.assertRaises(ValueError):
            propplan.bounds_size([])


if __name__ == "__main__":
    unittest.main()
