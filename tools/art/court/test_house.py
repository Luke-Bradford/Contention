"""Portable invariants for the released room family, wear and debris clock."""

import json
import unittest
from unittest.mock import patch
from pathlib import Path
from house_audio import TRACKS, mix, LENGTH, RATE
from house_cards import bounds, sheets_hash, write_cards
from house_review import frames, pins, FILES, match
import numpy as np

import house_clock as clock
from house_sheets import sources as sample, tile, wrap
from house_wear import SIZE, coordinates, texture
from house_verify import HERE, family, timing


def read(stem):
    return json.loads((HERE / (stem + ".json")).read_bytes())


class Window(unittest.TestCase):
    def test_corner_is_local(self):
        mask = texture()
        self.assertEqual(mask.shape, (SIZE, SIZE, 4))
        self.assertEqual(mask.dtype, np.uint8)
        self.assertFalse(mask[[0, -1, SIZE // 2], :].any())
        self.assertFalse(mask[:, [0, -1]].any())
        pts = np.array(
            [clock.CONTACT, (6, -3, 7), (8, -5, 1.2), (8, 4.8, 4), (-3, -5, 4)]
        )
        axes = np.eye(3)[[0, 2, 0, 0, 0]]
        uv = coordinates(pts, pts, axes)
        x, y = (uv * SIZE).astype(int).T
        samples = mask[SIZE - 1 - y, x]
        self.assertTrue((samples[:2, :2] > 230).all())
        self.assertFalse(samples[2:].any())
        self.assertTrue(
            np.array_equal(mask[:, :, 3], np.maximum(mask[:, :, 0], mask[:, :, 2]))
        )

    def test_both_volumes_finish_on_last_frame(self):
        self.assertTrue(
            clock.HIT < clock.START < clock.FLAME < clock.RISE < clock.COUNT
        )
        for grid, sources in [(clock.ROOM, clock.HEARTHS), (clock.PLUME, clock.VENTS)]:
            base, extent, step, first = grid
            n = np.array(extent) / step
            self.assertTrue(np.allclose(n, n.round()))
            self.assertEqual(
                max(b for *_, spans in sources for _, b in spans), clock.COUNT - 1
            )
            for p, radius, _, fuel, windows in sources:
                xyz = np.array(p) - base
                self.assertTrue(np.all(xyz > radius) and np.all(xyz + radius < extent))
                last = first
                for a, b in windows:
                    self.assertTrue(last < a < b < clock.COUNT)
                    if fuel:
                        self.assertGreaterEqual(a, clock.FLAME)
                    last = b + 1

    def test_shading(self):
        self.assertEqual(clock.ramp(0, 1, 2), 0)
        self.assertEqual(clock.ramp(3, 1, 2), 1)
        signal = [clock.flicker(i, 0) for i in range(clock.COUNT)]
        self.assertGreater(min(signal), 0.5)
        self.assertGreater(np.ptp(signal), 0.5)

    def test_reject_old_or_incomplete_states(self):
        street = read("street_release")
        family(read("house_kit"), street)
        for key, bad in [
            ("near", "stale"),
            ("triangles", 100000),
            ("wear_uv", 2),
            ("parent", "stale"),
        ]:
            record = read("house_kit")
            record["meshes"][1][key] = bad
            with self.assertRaises(ValueError):
                family(record, street)
        record = read("house_kit")
        record["meshes"].pop()
        with self.assertRaises(ValueError):
            family(record, street)

    def test_loop_time_and_margin(self):
        for i in range(64):
            frames = list(sample(i))
            self.assertAlmostEqual(sum(w for _, w in frames), 1)
            self.assertTrue(all(clock.RISE <= f < clock.COUNT for f, _ in frames))
        self.assertEqual(list(sample(63)), [(127, 1)])
        self.assertEqual(list(sample(0)), [(128, 1)])
        with self.assertRaises(ValueError):
            list(sample(64))
        with self.assertRaises(ValueError):
            wrap(np.zeros((64, 8, 8)))
        with self.assertRaises(ValueError):
            tile([(np.ones((256, 256, 4)), 1)])
        m = np.zeros((256, 256, 4))
        m[30:220, 30:220] = [1, 0.5, 0.2, 1]
        self.assertListEqual(
            tile([(m, 0.5), (m * 0, 0.5)])[32, 32].tolist(), [255, 128, 51, 128]
        )

    def test_contour_covers_shift_and_leaves_a_margin(self):
        p = read("house_cards")
        self.assertEqual(p["source"], sheets_hash())
        self.assertEqual(
            set(p["corners_px"]), {r["name"] for r in read("house_sheets")}
        )
        for polygon in p["corners_px"].values():
            self.assertEqual(len(polygon), 12)
            self.assertTrue(np.all((np.array(polygon) > 0) & (np.array(polygon) < 256)))
        y, x = np.indices((256, 256))
        self.assertEqual(len(bounds((x - 125) ** 2 + (y - 132) ** 2 < 73**2)), 12)
        with self.assertRaises(ValueError):
            bounds(x < 150)
        with self.assertRaises(ValueError):
            bounds(y < 0)

    def test_refit_is_idempotent_and_protects_different_data(self):
        existing = read("house_cards")
        with (
            patch("house_cards.fit", return_value=existing),
            patch.object(Path, "exists", return_value=True),
            patch.object(
                Path, "read_bytes", return_value=json.dumps(existing).encode()
            ),
            patch.object(Path, "open") as opening,
        ):
            write_cards(Path("."))
            opening.assert_not_called()
        with (
            patch("house_cards.fit", return_value={}),
            patch.object(Path, "exists", return_value=True),
            patch.object(
                Path, "read_bytes", return_value=json.dumps(existing).encode()
            ),
        ):
            with self.assertRaisesRegex(ValueError, "fresh Sheets"):
                write_cards(Path("."))

    def test_material_order_for_pinned_motion(self):
        self.assertEqual(len(clock.PIECES), len(read("house_motion")["landing_s"]))
        self.assertEqual(clock.PIECES[:7], ("sash",) + ("lath",) * 6)
        self.assertEqual(clock.PIECES[7:39], ("glass",) * 32)
        self.assertEqual(clock.PIECES[39:], ("masonry",) * 63)

    def test_audio_contact_and_distance(self):
        # The input fixture is synthetic. Verify the real bank separately on release.
        rng = np.random.default_rng(4)
        bank = {key: rng.normal(0, 0.003, 10 * RATE) for key, *_ in TRACKS}
        key = next(key for key in bank if "plaster" in key)
        offset = round(0.009 * RATE)
        bank[key][offset : offset + 96] = 0.82
        a, b = [mix(bank, far) for far in (False, True)]
        self.assertEqual(a.shape, (LENGTH, 2))
        self.assertFalse(np.array_equal(a[:, 0], a[:, 1]))
        self.assertGreater(a.std(), b.std())
        self.assertTrue(RATE <= np.argmax(abs(a[:, 0])) < RATE + 96)
        self.assertGreater(a[6 * RATE :].std(), a[:RATE].std())

    def test_stale_review_or_missing_still(self):
        released = {name: "video" for name in FILES}
        root = Path(".")
        with patch.object(
            Path, "read_bytes", return_value=json.dumps(released).encode()
        ):
            with patch("house_review.sha", return_value="video"):
                self.assertEqual(json.loads(pins(root, "release", FILES)), released)
            with patch("house_review.sha", return_value="old"):
                with self.assertRaises(ValueError):
                    pins(root, "release", FILES)
        released.pop("close.webp")
        with patch.object(
            Path, "read_bytes", return_value=json.dumps(released).encode()
        ):
            with self.assertRaises(ValueError):
                pins(root, "release", FILES)

    def test_continuity_rejects_local_and_overall_changes(self):
        first = np.full((360, 640), 128, dtype=np.uint8)
        self.assertEqual(match(first, first - 1), (1, 1))
        with self.assertRaises(ValueError):
            match(first, first + 5)
        other = first.copy()
        other[90:150, 235:295] = 94
        with self.assertRaises(ValueError):
            match(first, other)

    def test_frame_clock(self):
        with patch("house_review.check") as check:
            near = frames(Path("."), 40)
            self.assertEqual(len(near), 192)
            self.assertEqual(len(set(near[:24])), 1)
            self.assertEqual(near[24].name, "0024.png")
            self.assertEqual(near[-1].name, "0191.png")
            check.assert_any_call(near[-1], clock.REGION[40][2:])
            self.assertEqual(len(set(frames(Path("."), 0))), 192)
            with self.assertRaises(ValueError):
                frames(Path("."), 80)

    def test_persistent_motion(self):
        data = read("house_motion")
        timing(data)
        data["landing_s"][0] = 4.0
        with self.assertRaises(ValueError):
            timing(data)
