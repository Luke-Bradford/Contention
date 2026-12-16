"""CPU-only tests for the Vale film and road mask. No private art required."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deck_review
from deck_draw import Court
import runoff as bake
import runoff_stage as stage
import runoff_film as film
import runoff_review as review


class Road(TestCase):
    def test_surveys_must_match_the_bake_even_with_two_matching_records(self):
        record = json.loads((bake.HERE / bake.LABEL).read_bytes())
        self.assertEqual(record["survey"], bake.GRADE)
        record["survey"]["grade.npy"] = "a" * 64
        with TemporaryDirectory() as name:
            root = Path(name)
            (root / "Kit").mkdir()
            for folder in (root, root / "Kit"):
                (folder / bake.LABEL).write_text(json.dumps(record), encoding="utf8")
            with (
                patch.object(bake, "HERE", root),
                self.assertRaisesRegex(ValueError, "survey hashes"),
            ):
                bake.verify(root)

    def test_mass_retained_with_crossfall_and_wall(self):
        y, x = np.indices((17, 23))
        bed = 0.4 * x + 0.27 * y
        mask = x != 8
        edges = bake.links(mask)
        field = np.zeros_like(bed)
        field[9, 13] = 16
        for _ in range(100):
            field = bake.step(field, bed, edges, 0.1)
            self.assertGreaterEqual(field.min(), 0)
            self.assertAlmostEqual(field.sum(), 16)
        self.assertEqual(field[:, :9].sum(), 0)
        self.assertGreaterEqual(field[9, 13], 0.1)
        self.assertGreater(field[:, :13].sum(), field[:, 14:].sum())

    def test_diagonal_corner_does_not_leak(self):
        road = np.eye(3, dtype=bool)
        field = np.zeros((3, 3))
        field[1, 1] = 10
        np.testing.assert_array_equal(bake.step(field, 0, bake.links(road), 0), field)

    def test_footprint_checks(self):
        pixels = np.zeros((256, 256, 4), np.uint8)
        pixels[100, 100:104, 3] = 255
        pixels[100, 100:104, 0] = [0, 51, 153, 246]
        road = np.ones(pixels.shape[:2], bool)
        areas = bake.check_pixels(pixels, road)
        self.assertEqual(
            areas, [round(j * bake.STEP**2, 3) for j in (1, 2, 2, 3, 3, 4)]
        )
        road[100, 101] = False
        with self.assertRaisesRegex(ValueError, "boundary"):
            bake.check_pixels(pixels, road)
        road[100, 101] = True
        pixels[251, 100, 3] = 15
        with self.assertRaisesRegex(ValueError, "perimeter"):
            bake.check_pixels(pixels, road)

    def test_depth_unprojects_to_pixel_centre(self):
        c = Court.__new__(Court)
        c.eye = np.array([4.0, -3.0, 43.0])
        c.back = np.array([0.0, -0.6, 0.8])
        c.up = np.array([0.0, 0.8, 0.6])
        c.right = np.array([1.0, 0.0, 0.0])
        c.focal = 1370
        x, y, z = np.array([323, 1163]), np.array([375, 744]), np.array([49.0, 171.0])
        for i, p in enumerate(stage.contact(c, x, y, z)):
            np.testing.assert_allclose(c.project(p)[:3], [x[i] + 0.5, y[i] + 0.5, z[i]])

    def test_mask_discards_steel_and_empty_texels_do_not_advance_the_clock(self):
        x, y = bake.centres()
        z = np.full(x.shape, 11.96)
        road = np.ones(x.shape, bool)
        film = np.zeros((*x.shape, 4), "f")
        film[137, 124] = (0.8, 0.4, 0.3, 1)
        pt = [x[137, 124] + 0.25 * bake.STEP, y[137, 124], z[137, 124]]
        points = np.array([pt, [pt[0], pt[1], 12.15], [494.0, 588.0, 11.96]])
        result = stage.sample(film, z, road, points)
        np.testing.assert_allclose(result[0], [0.8, 0.4, 0.3, 0.75], atol=1e-6)
        self.assertFalse(result[1:, 3].any())
        road[137, 124] = False
        self.assertFalse(stage.sample(film, z, road, points)[:, 3].any())

    def test_flecks_touch_down_on_survey_and_start_secondary_jumps(self):
        z = np.full((bake.N, bake.N), 11.945)
        arcs = list(stage.ember_paths(z, np.ones_like(z, bool)))
        self.assertEqual(len(arcs), 19 * 4)
        for i in range(0, len(arcs), 4):
            born, p, v, life = arcs[i]
            end = p + life * v - 4.905 * life**2 * stage.UP
            self.assertAlmostEqual(end[2], 11.961)
            for t, q, u, dt in arcs[i + 1 : i + 4]:
                self.assertAlmostEqual(t, born + life)
                np.testing.assert_allclose(q, end)
                self.assertAlmostEqual(
                    (q + dt * u - 4.905 * dt**2 * stage.UP)[2], end[2]
                )
        with self.assertRaises(ValueError):
            list(stage.ember_paths(z, np.zeros_like(z, bool)))

    def test_light_extinguishes_then_wisps_stop(self):
        self.assertEqual(stage.clock(stage.LEAD), 0)
        self.assertEqual(stage.clock(stage.LEAD + bake.FLOW_TIME), 1)
        self.assertEqual(stage.levels(2, False), (1, 0, 1, 0))
        self.assertEqual(stage.levels(2, True), (1, 1, 1, 0))
        self.assertEqual(stage.levels(7, True), (0, 0, 0, 1))
        self.assertEqual(stage.levels(9.7, True), (0, 0, 0, 0))

    def test_landing_handles_the_end_of_audio_without_wrapping(self):
        samples = stage.SECONDS * film.RATE

        def cue(when):
            return film.mix(40, "spill", np.ones(64), [(when, None, None, 0.0)])

        with patch.object(
            film, "sound", return_value=np.zeros((samples, 2), dtype="<i2")
        ):
            for when in (
                -0.01,
                stage.SECONDS,
                np.nan,
                stage.SECONDS - 0.25 / film.RATE,
            ):
                with self.assertRaisesRegex(ValueError, "Landing outside clip"):
                    cue(when)
            final = cue(stage.SECONDS - 3 / film.RATE)
            self.assertFalse(final[:-3].any())
            self.assertTrue(final[-3:].any())

    def test_stereo_changes_only_during_spill(self):
        z = np.full((bake.N, bake.N), 11.945)
        arcs = list(stage.ember_paths(z, np.ones_like(z, bool)))
        a, b = [film.mix(40, take, np.ones(64), arcs) for take in stage.VARIANTS]
        self.assertEqual(a.shape, (10 * film.RATE, 2))
        np.testing.assert_array_equal(a[: film.RATE], b[: film.RATE])
        self.assertFalse(np.array_equal(a, b))
        np.testing.assert_array_equal(a[6 * film.RATE :], b[6 * film.RATE :])
        self.assertLess(b[-film.RATE :].std(), b[: film.RATE].std() * 0.4)


class Player(TestCase):
    def test_indeterminate_frame_rate_rejected_with_movie_name(self):
        for stream in ({}, {"avg_frame_rate": "0/0"}, {"avg_frame_rate": "bad"}):
            raw = json.dumps({"streams": [stream, {}]}).encode()
            with (
                patch.object(deck_review.subprocess, "check_output", return_value=raw),
                self.assertRaisesRegex(ValueError, "Wrong format dry40"),
            ):
                deck_review.inspect(Path("."), "dry40", "ffmpeg")

    def test_page_pins(self):
        rec = json.loads((bake.HERE / "runoff_review.json").read_bytes())

        def html(pins):
            return deck_review.page(pins, review.FILES, "runoff_review.html")

        self.assertEqual(sha256(html(rec["media"])).hexdigest(), rec["html"])
        for bad in ["", "a" * 63, rec["media"]["impact.webp"]]:
            with self.assertRaises(ValueError):
                html(dict(rec["media"], **{"dry40.mp4": bad}))

    def test_snapshot_and_fresh_reader(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            (root / "light").mkdir()
            for file in review.FILES:
                (root / "light" / file).write_bytes(file.encode())
            pins = deck_review.read_media(root / "light", review.FILES)
            dest = deck_review.snapshot(root, pins, review.FILES)
            deck_review.check_reader(dest, pins, "runoff_review.py")
            (dest / "dry150.mp4").write_bytes(b"drift")
            with self.assertRaises(ValueError):
                deck_review.snapshot(root, pins, review.FILES)
            with self.assertRaises(ValueError):
                deck_review.snapshot(root, {}, {"../dry150.mp4"})
