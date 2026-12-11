"""Tests of the match report (#725) on small generated images: an object moved by a known amount reports that amount."""
import json
import pathlib
import tempfile
import unittest

import numpy as np
from PIL import Image

import match_report as mr

W, H = 200, 100


def rect_outline(x0, y0, x1, y1):
    """Corners of a rectangle covering pixels x0..x1, y0..y1 inclusive."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def paint(img, x0, y0, x1, y1, colour):
    img[y0:y1 + 1, x0:x1 + 1] = colour


# Three objects: a near house, a mid roof strip, a far wood.
HOUSE = (20, 30, 59, 49)    # 40 x 20 px
ROOF = (100, 10, 139, 29)   # 40 x 20 px
WOOD = (150, 60, 189, 89)   # 40 x 30 px


def register():
    return {"frame": [W, H], "objects": [
        {"id": "house", "class": "walls", "tier": "near", "outline": rect_outline(*HOUSE)},
        {"id": "roof", "class": "roofs", "tier": "mid", "outline": rect_outline(*ROOF)},
        {"id": "wood", "class": "canopy", "tier": "far", "outline": rect_outline(*WOOD)},
    ]}


def id_capture(shifts):
    """The id capture with each object drawn in its id colour, moved by (dx, dy) pixels from its registered place."""
    img = np.zeros((H, W, 3), np.uint8)
    for n, (box, key) in enumerate(((HOUSE, "house"), (ROOF, "roof"), (WOOD, "wood")), start=1):
        if key in shifts:
            dx, dy = shifts[key]
            paint(img, box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy, mr.id_colour(n))
    return img


def flat(colour):
    img = np.empty((H, W, 3), np.uint8)
    img[:] = colour
    return img


class IdColours(unittest.TestCase):
    def test_unique_and_far_apart(self):
        cols = [mr.id_colour(n) for n in range(1, 216)]
        self.assertEqual(len(set(cols)), 215)
        self.assertNotIn((0, 0, 0), cols)
        for a in cols[:40]:
            for b in cols[:40]:
                if a != b:
                    self.assertGreaterEqual(max(abs(x - y) for x, y in zip(a, b)), 51)

    def test_pinned_to_the_engine_table(self):
        # Source/Contention/Private/ContentionSceneGateTests.cpp pins the same values.
        for n, want in ((1, (51, 0, 0)), (2, (102, 0, 0)), (6, (0, 51, 0)), (7, (51, 51, 0)), (36, (0, 0, 51)), (215, (255, 255, 255))):
            self.assertEqual(mr.id_colour(n), want)

    def test_out_of_range(self):
        with self.assertRaises(ValueError):
            mr.id_colour(0)
        with self.assertRaises(ValueError):
            mr.id_colour(216)


class Objects(unittest.TestCase):
    def report(self, shifts, **kw):
        return mr.build_report(flat((90, 90, 90)), flat((90, 90, 90)), id_capture(shifts), register(), **kw)

    def by_id(self, rep):
        return {r["id"]: r for r in rep["objects"]}

    def test_rasteriser_covers_boundary(self):
        self.assertEqual(int(mr.rasterise(rect_outline(*HOUSE), (W, H), (W, H)).sum()), 40 * 20)

    def test_perfect_match_passes(self):
        rep = self.report({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)})
        for r in rep["objects"]:
            self.assertEqual(r["offset"], 0.0)
            self.assertEqual(r["iou"], 1.0)
            self.assertEqual(r["status"], "ok")
        self.assertTrue(rep["gate_pass"])

    def test_known_shift_is_reported(self):
        rep = self.report({"house": (4, -2), "roof": (0, 0), "wood": (0, 0)})
        house = self.by_id(rep)["house"]
        self.assertAlmostEqual(house["dx"], 4 / W, places=9)       # 4 px of 200 = 2 %
        self.assertAlmostEqual(house["dy"], -2 / H, places=9)      # -2 px of 100 = -2 %
        self.assertAlmostEqual(house["offset"], 0.02, places=9)
        # 40 x 20 boxes, overlap 36 x 18 = 648; union 2 * 800 - 648
        self.assertAlmostEqual(house["iou"], 648 / (1600 - 648), places=9)
        self.assertEqual(house["status"], "ok")   # 2 % is inside the near tolerance, iou 0.68 above 0.6

    def test_shift_over_tolerance_fails(self):
        rep = self.report({"house": (10, 0), "roof": (0, 0), "wood": (0, 0)})
        house = self.by_id(rep)["house"]
        self.assertAlmostEqual(house["offset"], 0.05, places=9)
        self.assertEqual(house["status"], "off")
        self.assertFalse(rep["gate_pass"])
        self.assertEqual(rep["off"], ["house"])
        self.assertEqual(rep["worst"][0], "house")

    def test_far_group_has_its_own_tolerance(self):
        # 5 px = 2.5 % of the width: over the near 2 % but inside the far 3 %, and the overlap stays above 0.5.
        rep = self.report({"house": (0, 0), "roof": (0, 0), "wood": (5, 0)})
        self.assertEqual(self.by_id(rep)["wood"]["status"], "ok")
        rep = self.report({"house": (5, 0), "roof": (0, 0), "wood": (0, 0)})
        self.assertEqual(self.by_id(rep)["house"]["status"], "off")

    def test_offset_only_class_is_gated_on_offset_and_reports_overlap(self):
        """Lead ruling #731: a stand-in class passes on offset alone; its overlap is in the report and out of the gate."""
        shift = {"house": (0, 9), "roof": (0, 0), "wood": (0, 0)}       # 9 px of 100 = 9 % up: overlap 40 x 11 over 1,160 = 0.38
        reg = register()
        reg["tolerance"] = {"near": {"offset": 0.10}}
        plain = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), id_capture(shift), reg)
        self.assertEqual(self.by_id(plain)["house"]["status"], "off")             # the overlap gate fails it
        reg["offset_only_classes"] = ["walls"]
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), id_capture(shift), reg)
        house = self.by_id(rep)["house"]
        self.assertLess(house["iou"], 0.6)
        self.assertEqual(house["status"], "ok")
        self.assertFalse(house["iou_gated"])
        self.assertTrue(self.by_id(plain)["house"]["iou_gated"])

    def test_register_tolerance_overrides(self):
        reg = register()
        reg["tolerance"] = {"near": {"offset": 0.10}}
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), id_capture({"house": (10, 0), "roof": (0, 0), "wood": (0, 0)}), reg)
        self.assertEqual(self.by_id(rep)["house"]["status"], "ok")

    def test_worst_ten_is_sorted_and_capped(self):
        objs = [{"id": f"o{i}", "class": "walls", "tier": "near", "outline": rect_outline(i * 10, 0, i * 10 + 7, 9)} for i in range(12)]
        reg = {"frame": [W, H], "objects": objs}
        ids = np.zeros((H, W, 3), np.uint8)
        for i in range(12):
            paint(ids, i * 10 + (i % 4), 0, i * 10 + 7 + (i % 4), 9, mr.id_colour(i + 1))
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, reg)
        self.assertEqual(len(rep["worst"]), 10)
        offsets = [self.by_id(rep)[i]["offset"] for i in rep["worst"]]
        self.assertEqual(offsets, sorted(offsets, reverse=True))

    def test_object_missing_from_the_scene(self):
        scene = {"house": list(mr.id_colour(1)), "roof": list(mr.id_colour(2))}   # no wood
        rep = self.report({"house": (0, 0), "roof": (0, 0)}, scene_ids=scene)
        self.assertEqual(rep["not_in_scene"], ["wood"])
        self.assertEqual(self.by_id(rep)["wood"]["status"], "not in scene")
        self.assertFalse(rep["gate_pass"])

    def test_object_in_the_scene_but_not_seen(self):
        rep = self.report({"house": (0, 0), "roof": (0, 0)})   # nothing drawn for wood, no scene list
        self.assertEqual(rep["not_visible"], ["wood"])
        self.assertFalse(rep["gate_pass"])

    def test_a_speck_is_not_a_visible_object(self):
        ids = id_capture({"house": (0, 0), "roof": (0, 0)})
        paint(ids, 150, 60, 151, 61, mr.id_colour(3))      # 4 pixels of the wood's colour
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, register())
        self.assertEqual(rep["not_visible"], ["wood"])

    def test_object_in_the_scene_but_not_in_the_register(self):
        scene = {k: list(mr.id_colour(n)) for n, k in enumerate(("house", "roof", "wood"), start=1)}
        scene["shed"] = list(mr.id_colour(4))
        ids = id_capture({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)})
        paint(ids, 5, 80, 30, 95, mr.id_colour(4))
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, register(), scene_ids=scene)
        self.assertEqual(rep["extra_in_scene"], ["shed"])
        self.assertFalse(rep["gate_pass"])

    def test_unknown_colour_in_the_id_capture(self):
        ids = id_capture({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)})
        paint(ids, 5, 80, 30, 95, (200, 200, 200))      # something drawn that is not registered (and not a known colour)
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, register())
        self.assertEqual(rep["unregistered_colours"][0]["colour"], [200, 200, 200])
        self.assertFalse(rep["gate_pass"])

    def test_edge_blend_lines_are_not_objects(self):
        # A 102 region against black: the capture holds one-pixel lines of 51 (the half) along the edge, which is another object's colour.
        ids = np.zeros((H, W, 3), np.uint8)
        paint(ids, 100, 20, 139, 59, mr.id_colour(2))
        ids[20:60, 99] = mr.id_colour(1)                      # a blend column beside it
        ids[19, 100:140] = mr.id_colour(1)                    # and a blend row above it
        self.assertEqual(int(mr.id_mask(ids, mr.id_colour(1)).sum()), 0)
        self.assertEqual(int(mr.id_mask(ids, mr.id_colour(2)).sum()), 40 * 40)   # the whole 40 x 40 block survives

    def test_outline_wholly_outside_the_frame(self):
        reg = register()
        reg["objects"][0]["outline"] = rect_outline(500, 500, 540, 520)     # the frame is 200 x 100
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), id_capture({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)}), reg)
        self.assertEqual(self.by_id(rep)["house"]["status"], "off")
        self.assertFalse(rep["gate_pass"])
        mr.format_report(rep)

    def test_edge_blends_between_objects_are_not_unregistered(self):
        ids = id_capture({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)})
        ids[:, 80] = (200, 200, 200)      # a one-pixel column of an unknown colour, 100 px: well over the share limit once repeated
        ids[:, 81] = (190, 190, 190)
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, register())
        self.assertEqual(rep["unregistered_colours"], [])

    def test_register_errors(self):
        for bad in ({"objects": []}, {"objects": [{"id": "a", "class": "c", "tier": "near"}]},
                    {"objects": [{"id": "a", "class": "c", "tier": "huge", "outline": rect_outline(0, 0, 5, 5)}]},
                    {"objects": [{"id": "a", "class": "c", "tier": "near", "outline": rect_outline(0, 0, 5, 5)}] * 2}):
            with self.assertRaises(ValueError):
                mr.check_register(bad)


class Bands(unittest.TestCase):
    def test_brightness_percentiles_and_coverage(self):
        target, game = flat((0, 0, 0)), flat((0, 0, 0))
        for img, grey in ((target, 100), (game, 150)):
            for box in (HOUSE, ROOF, WOOD):
                paint(img, *box, (grey, grey, grey))
        rep = mr.build_report(target, game, id_capture({"house": (0, 0), "roof": (0, 0), "wood": (0, 0)}), register())
        near = rep["bands"]["near"]
        want_t = float(mr.srgb_to_linear(np.array([100]))[0])
        want_g = float(mr.srgb_to_linear(np.array([150]))[0])
        for v in near["target_brightness_p5_p50_p95"]:
            self.assertAlmostEqual(v, want_t, places=9)
        for v in near["game_brightness_p5_p50_p95"]:
            self.assertAlmostEqual(v, want_g, places=9)
        self.assertAlmostEqual(near["coverage"]["walls"]["target_pct"], 100 * 800 / (W * H), places=9)
        self.assertAlmostEqual(near["coverage"]["walls"]["diff_pp"], 0.0, places=9)

    def test_coverage_difference_in_points(self):
        # The game's roof strip is half as tall as the target's: 10 rows missing = 400 px of 20,000 = 2 pp, inside the gate.
        ids = id_capture({"house": (0, 0), "wood": (0, 0)})
        paint(ids, ROOF[0], ROOF[1], ROOF[2], ROOF[1] + 9, mr.id_colour(2))
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, register())
        cov = rep["bands"]["mid"]["coverage"]["roofs"]
        self.assertAlmostEqual(cov["diff_pp"], -2.0, places=9)
        self.assertTrue(cov["ok"])
        # The same strip when the gate is 1 point: fails, and the report says which.
        reg = register()
        reg["coverage_gate_pp"] = 1
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), ids, reg)
        self.assertEqual(rep["coverage_failures"], ["mid/roofs"])

    def test_text_outputs_list_tiers(self):
        rep = mr.build_report(flat((9, 9, 9)), flat((9, 9, 9)), id_capture({"house": (0, 0)}), register())
        text = mr.format_bands(rep)
        for tier in mr.TIERS:
            self.assertIn(f"{tier}:", text)
        self.assertIn("not visible", mr.format_report(rep))


class Pictures(unittest.TestCase):
    def test_blur_of_a_flat_plane_is_flat_and_of_an_edge_is_soft(self):
        plane = np.zeros((40, 80))
        plane[:, 40:] = 1.0
        blurred = mr.gaussian_blur(plane, 4.0)
        self.assertAlmostEqual(blurred[20, 0], 0.0, places=6)
        self.assertAlmostEqual(blurred[20, 79], 1.0, places=6)
        self.assertAlmostEqual(blurred[20, 39], 0.5, delta=0.1)
        self.assertAlmostEqual(float(mr.gaussian_blur(np.full((30, 30), 0.3), 5.0).std()), 0.0, places=9)

    def test_overlay_is_the_half_mix_and_resizes_the_target(self):
        out = mr.overlay_image(flat((200, 100, 0)), flat((0, 100, 100)), 0.5)
        self.assertEqual(tuple(out[0, 0]), (100, 100, 50))
        big = np.full((H * 2, W * 2, 3), 200, np.uint8)
        self.assertEqual(mr.overlay_image(big, flat((0, 0, 0))).shape, (H, W, 3))

    def test_blur_sheet_has_four_rows_and_two_columns(self):
        sheet = mr.blur_pair_sheet(flat((50, 60, 70)), flat((70, 60, 50)), panel_width=100)
        self.assertEqual(sheet.size[0], 200)
        self.assertEqual(sheet.size[1], 4 * (50 + 14))


class CommandLine(unittest.TestCase):
    def test_end_to_end_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            target = flat((80, 120, 60))
            Image.fromarray(target).save(tmp / "target.png")
            Image.fromarray(flat((90, 120, 60))).save(tmp / "game.png")
            Image.fromarray(id_capture({"house": (2, 0), "roof": (0, 0), "wood": (0, 0)})).save(tmp / "ids.png")
            (tmp / "register.json").write_text(json.dumps(register()), encoding="utf-8")
            code = mr.main(["report", "--target", str(tmp / "target.png"), "--game", str(tmp / "game.png"), "--ids", str(tmp / "ids.png"),
                            "--register", str(tmp / "register.json"), "--out", str(tmp / "out")])
            self.assertEqual(code, 0)
            for name in ("blur_pair.png", "outlines.png", "report.txt", "report.json", "bands.txt", "pair_target.png", "pair_game.png"):
                self.assertTrue((tmp / "out" / name).exists(), name)
            self.assertEqual(Image.open(tmp / "out" / "pair_target.png").size, Image.open(tmp / "out" / "pair_game.png").size)
            rep = json.loads((tmp / "out" / "report.json").read_text(encoding="utf-8"))
            house = next(r for r in rep["objects"] if r["id"] == "house")
            self.assertAlmostEqual(house["dx"], 2 / W, places=9)
            mr.main(["overlay", "--target", str(tmp / "target.png"), "--game", str(tmp / "game.png"), "--out", str(tmp / "overlay.png")])
            self.assertEqual(tuple(np.asarray(Image.open(tmp / "overlay.png"))[0, 0]), (85, 120, 60))

    def test_failing_gate_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            for name in ("target", "game"):
                Image.fromarray(flat((50, 50, 50))).save(tmp / f"{name}.png")
            Image.fromarray(id_capture({"house": (12, 0), "roof": (0, 0), "wood": (0, 0)})).save(tmp / "ids.png")
            (tmp / "register.json").write_text(json.dumps(register()), encoding="utf-8")
            args = ["report", "--target", str(tmp / "target.png"), "--game", str(tmp / "game.png"), "--ids", str(tmp / "ids.png"),
                    "--register", str(tmp / "register.json"), "--out", str(tmp / "out")]
            self.assertEqual(mr.main(args), 1)
            self.assertEqual(mr.main(args + ["--no-fail"]), 0)


if __name__ == "__main__":
    unittest.main()
