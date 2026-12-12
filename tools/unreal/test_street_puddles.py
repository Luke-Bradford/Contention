"""Tests for street_puddles.py (plain Python): python tools/unreal/test_street_puddles.py"""
import math
import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_puddles as pud  # noqa: E402

PACK = "D:/Contention/work/assets-r11/puddle_masks"
YARDS = [(-75.0, -55.0, -9.5, 175.0), (9.0, -55.0, 85.0, 175.0)]
KEEP = [(-60.0, 60.0, -20.0, 80.0)]
DAMAGE = [(-22.0, 64.0, 14.0, 0.45), (19.0, 36.0, 10.0, 0.5)]
HARD = [(-7.0, -60.0, 7.0, 180.0)]


def make_plan(**changes):
    args = dict(road_half_m=4.5, road_y=(-60.0, 180.0), yards=YARDS, keep_out=KEEP, damage=DAMAGE, hard=HARD)
    args.update(changes)
    return pud.plan(args["road_half_m"], args["road_y"], args["yards"], args["keep_out"], args["damage"], args["hard"])


def png(w, h, rows, depth=8):
    """A grey PNG of the rows (lists of ints), each filtered with filter type n of its row index mod 5."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    bpp = depth // 8
    raw, prev = b"", bytes(w * bpp)
    for r, row in enumerate(rows):
        line = b"".join(v.to_bytes(bpp, "big") for v in row)
        kind = r % 5
        out = bytearray()
        for i, byte in enumerate(line):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if kind == 0:
                pred = 0
            elif kind == 1:
                pred = a
            elif kind == 2:
                pred = b
            elif kind == 3:
                pred = (a + b) >> 1
            else:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
            out.append((byte - pred) & 255)
        raw += bytes([kind]) + bytes(out)
        prev = line
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class PlanTests(unittest.TestCase):
    def test_masks_fit_the_engine_limit(self):
        for mask in (pud.ROAD_MASK, pud.YARD_MASK):
            w, h = pud.check_mask(mask, "mask")
            self.assertTrue(w <= pud.MAX_PX and h <= pud.MAX_PX)
        self.assertEqual(pud.check_mask(pud.ROAD_MASK, "road"), (300, 8000))
        with self.assertRaises(pud.PuddleError):
            pud.check_mask({**pud.ROAD_MASK, "res": 0.001}, "road")

    def test_the_plan_is_seeded(self):
        self.assertEqual(make_plan(), make_plan())
        self.assertNotEqual(make_plan(), pud.plan(4.5, (-60.0, 180.0), YARDS, KEEP, DAMAGE, HARD, seed=1))

    def test_road_stamps_stay_in_the_lanes_and_gutters_and_off_the_crown(self):
        road, _yard = make_plan()
        lanes = [s for s in road if pud.STAMPS[s["id"]][0] == "road"]
        kerbs = [s for s in road if pud.STAMPS[s["id"]][0] == "kerb"]
        self.assertTrue(lanes and kerbs)
        self.assertEqual(len(lanes) + len(kerbs), len(road))
        for s in lanes:
            self.assertTrue(pud.CROWN_M - 1e-9 <= abs(s["x"]) <= pud.LANE_M + pud.PAIR_M, s)
            self.assertTrue(-60.0 <= s["y"] <= 180.0 + pud.PAIR_M, s)
        for s in kerbs:
            self.assertAlmostEqual(abs(s["x"]), 4.5 - pud.GUTTER_AT_M, delta=0.2 + 1e-9)
            self.assertTrue(abs((s["yaw_deg"] - 90.0 + 180.0) % 360.0 - 180.0) <= 6.0, s)   # along the street

    def test_road_clusters_are_apart_and_counts_are_in_the_readme_range(self):
        road, _yard = make_plan()
        lanes = [s for s in road if pud.STAMPS[s["id"]][0] == "road"]
        area = 2.0 * (pud.LANE_M - pud.CROWN_M) * 240.0
        per_100 = len(lanes) / area * 100.0
        self.assertTrue(2.0 <= per_100 <= 6.0, per_100)   # the pack's README: 4-6 to start with, dry gaps between
        firsts = [s for s in lanes]
        near = sum(1 for i, a in enumerate(firsts) for b in firsts[i + 1:] if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 0.3)
        self.assertEqual(near, 0)

    def test_wheel_tracks_lie_along_the_traffic(self):
        road, _yard = make_plan()
        tracks = [s for s in road if s["id"] == "wheel_track_pockets"]
        self.assertTrue(tracks)
        self.assertTrue(all(abs(s["yaw_deg"] - 90.0) <= 8.0 for s in tracks))

    def test_scales_are_independent_and_in_range(self):
        road, yard = make_plan()
        self.assertTrue(all(pud.SCALE[0] <= s[k] <= pud.SCALE[1] for s in road + yard for k in ("sx", "sy")))
        self.assertTrue(any(abs(s["sx"] - s["sy"]) > 0.05 for s in road + yard))

    def test_yard_stamps_are_in_yards_outside_keep_outs_and_nearer_the_wet_ground(self):
        _road, yard = make_plan()
        self.assertTrue(yard)
        for s in yard:
            self.assertEqual(pud.STAMPS[s["id"]][0], "yard")
            self.assertFalse(-60.0 <= s["x"] <= -20.0 and 60.0 <= s["y"] <= 80.0, s)
        self.assertTrue(all(any(x0 - pud.YARD_PARTNER_M[1] <= s["x"] <= x1 + pud.YARD_PARTNER_M[1] for x0, _y0, x1, _y1 in YARDS)
                            for s in yard))
        near = sum(1 for s in yard if min(abs(s["x"]) - 7.0, 99.0) < pud.YARD_NEAR_M)
        self.assertGreater(near, len(yard) / 3)

    def test_the_plan_names_only_known_stamps(self):
        road, yard = make_plan()
        self.assertTrue({s["id"] for s in road + yard} <= set(pud.STAMPS))
        self.assertEqual(len(pud.STAMPS), 8)

    def test_bad_inputs_stop_the_plan(self):
        for changes in ({"road_half_m": 1.0}, {"road_y": (5.0, 5.0)}, {"road_half_m": float("nan")},
                        {"yards": [(0.0, 0.0, -1.0, 1.0)]}, {"damage": [(0.0, 0.0, float("inf"), 1.0)]}):
            with self.assertRaises(pud.PuddleError, msg=repr(changes)):
                make_plan(**changes)

    @unittest.skipUnless(os.path.isdir(PACK), "the art pack is not on this machine")
    def test_the_stamp_table_is_the_packs_catalog(self):
        got = pud.catalog(PACK)
        self.assertEqual(set(got), set(pud.STAMPS))
        for sid, (surface, extent, depth) in pud.STAMPS.items():
            self.assertEqual((surface, extent, depth), got[sid], sid)
        self.assertEqual(max(d for _s, _e, d in pud.STAMPS.values()), pud.DEPTH_MAX_MM)


class ImageTests(unittest.TestCase):
    def test_png_decode_reads_every_filter_in_8_and_16_bit(self):
        for depth in (8, 16):
            top = 255 if depth == 8 else 65535
            rows = [[(r * 37 + c * 11) % (top + 1) for c in range(7)] for r in range(11)]
            w, h, got = pud.decode_png(png(7, 11, rows, depth))
            self.assertEqual((w, h), (7, 11))
            self.assertEqual(got, rows, f"{depth}-bit")

    def test_png_decode_refuses_what_it_cannot_read(self):
        with self.assertRaises(pud.PuddleError):
            pud.decode_png(b"nope")
        with self.assertRaises(pud.PuddleError):
            pud.decode_png(png(2, 2, [[0, 0], [0, 0]], 8).replace(b"\x08\x00\x00\x00\x00", b"\x08\x02\x00\x00\x00", 1))

    def test_encode_then_decode_through_a_grey_reader_keeps_the_pixels(self):
        rgb = bytearray([10, 20, 0, 30, 40, 0, 50, 60, 0, 70, 80, 0])
        data = pud.encode_png_rgb(2, 2, rgb)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        raw = b""
        pos = 8
        while pos < len(data):
            length, kind = struct.unpack(">I4s", data[pos:pos + 8])
            if kind == b"IDAT":
                raw += data[pos + 8:pos + 8 + length]
            pos += 12 + length
        self.assertEqual(zlib.decompress(raw), b"\x00" + bytes(rgb[:6]) + b"\x00" + bytes(rgb[6:]))

    def test_reduce_averages_boxes(self):
        rows = [[0, 0, 255, 255], [0, 0, 255, 255], [255, 255, 0, 0], [255, 255, 0, 0]]
        self.assertEqual(pud.reduce_image(4, 4, rows, 2, 255.0), [[0.0, 1.0], [1.0, 0.0]])


class RasteriseTests(unittest.TestCase):
    SOLID = ([[1.0] * 8 for _ in range(8)], [[0.5] * 8 for _ in range(8)])

    def mask(self):
        return {"x0": -2.0, "x1": 2.0, "y0": -2.0, "y1": 2.0, "res": 0.1}

    def test_a_stamp_paints_its_rectangle_and_nothing_else(self):
        stamp = {"id": "spalled_bowl", "x": 0.0, "y": 0.0, "yaw_deg": 0.0, "sx": 1.0, "sy": 1.0}
        rgb = pud.rasterise(self.mask(), [stamp], {"spalled_bowl": self.SOLID})
        w = 40

        def at(x, y):
            return rgb[((int((2.0 - y) / 0.1)) * w + int((x + 2.0) / 0.1)) * 3:][:3]
        self.assertEqual(tuple(at(0.0, 0.0)), (255, 128, 0))
        self.assertEqual(tuple(at(0.9, 0.0)), (255, 128, 0))      # inside the 2.05 m extent
        self.assertEqual(tuple(at(1.5, 0.0)), (0, 0, 0))          # outside it
        self.assertEqual(tuple(at(0.0, 1.5)), (0, 0, 0))

    def test_yaw_turns_the_rectangle_and_depth_scales_with_the_stamp(self):
        wide = {"id": "broken_gutter", "x": 0.0, "y": 0.0, "yaw_deg": 90.0, "sx": 1.0, "sy": 1.0}   # 2.95 x 1.3, turned north
        rgb = pud.rasterise(self.mask(), [wide], {"broken_gutter": self.SOLID})

        def at(x, y):
            return tuple(rgb[((int((2.0 - y) / 0.1)) * 40 + int((x + 2.0) / 0.1)) * 3:][:3])
        self.assertEqual(at(0.0, 1.2)[0], 255)    # along y now
        self.assertEqual(at(1.2, 0.0), (0, 0, 0))
        self.assertEqual(at(0.0, 1.2)[1], round(0.5 * 19.0 / 31.0 * 255.0))   # 19 mm of 31 mm

    def test_overlap_takes_the_larger_value(self):
        a = {"id": "spalled_bowl", "x": 0.0, "y": 0.0, "yaw_deg": 0.0, "sx": 1.0, "sy": 1.0}
        faint = ([[0.4] * 8 for _ in range(8)], [[1.0] * 8 for _ in range(8)])
        both = pud.rasterise(self.mask(), [a, dict(a)], {"spalled_bowl": faint})
        one = pud.rasterise(self.mask(), [a], {"spalled_bowl": faint})
        self.assertEqual(both, one)

    def test_a_stamp_off_the_mask_is_clipped_not_an_error(self):
        edge = {"id": "spalled_bowl", "x": 2.0, "y": 0.0, "yaw_deg": 0.0, "sx": 1.0, "sy": 1.0}
        far = {"id": "spalled_bowl", "x": 50.0, "y": 0.0, "yaw_deg": 0.0, "sx": 1.0, "sy": 1.0}
        rgb = pud.rasterise(self.mask(), [edge, far], {"spalled_bowl": self.SOLID})
        self.assertTrue(any(rgb[0::3]))
        self.assertEqual(len(rgb), 40 * 40 * 3)

    def test_the_source_is_the_pack_when_it_is_here(self):
        if not os.path.isdir(PACK):
            self.skipTest("the art pack is not on this machine")
        alpha, depth = pud.load_stamp(PACK, "yard_hollow")
        self.assertEqual((len(alpha), len(alpha[0])), (pud.SOURCE_PX, pud.SOURCE_PX))
        self.assertEqual(alpha[0][0], 0.0)    # the dry border
        self.assertTrue(max(max(r) for r in alpha) > 0.9)
        self.assertTrue(0.0 < max(max(r) for r in depth) <= 1.0)


if __name__ == "__main__":
    unittest.main()
