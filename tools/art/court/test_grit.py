"""Source-only checks for the street impact study."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory
import sys
from hashlib import sha256
from unittest import TestCase
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grit_review import page, HERE
from grit_kit import bake
from grit_movie import SAMPLES
from grit_audio import landings, RATE
from grit_field import Field, pack, pack_far, unpack, unpack_far, blocks, reduce
from grit_ground import deposit, mark
from grit_layout import CUES, N, HEIGHT, WIDTH
from grit_spray import spray, visible, FAR
from grit_view import illuminate, interpolate
from street_timing import BEATS, FRAMES, FPS


class Dust(TestCase):
    def test_existing_kit_is_never_rebaked(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit = root / "Kit"
            kit.mkdir()
            for name in ("verge.exr", "road.exr", "road.png"):
                (kit / name).write_bytes(b"kept")
            with self.assertRaisesRegex(ValueError, "fresh folder"):
                bake(root)
            self.assertEqual((kit / "road.png").read_bytes(), b"kept")

    def test_both_films_and_controls_pinned(self):
        record = json.loads((HERE / "grit_review.json").read_bytes())
        media = record["media"]
        html = page(media)
        self.assertEqual(sha256(html).hexdigest(), record["html"])
        for digest in json.loads((HERE / "street_review.json").read_bytes()).values():
            self.assertIn(digest.encode(), html)
        for name in ("40.mp4", "150.mp4", "four.mp4", "cover.webp"):
            with self.assertRaises(ValueError):
                page({k: v for k, v in media.items() if k != name})

    def test_cost_record_covers_both_materials_at_same_times(self):
        report = json.loads((HERE / "grit_cost.json").read_bytes())
        self.assertLess(report["four"]["peak"], report["40"]["peak"] * 0.2)
        for h in (40, 150):
            rows = report[f"comparison_{h}"]
            self.assertEqual([r["frame"] for r in rows], list(SAMPLES))
            for row in rows:
                if row["frame"] in (33, 57, 73):
                    self.assertLess(row["coarse_area"], row["full"])
                if row["frame"] >= BEATS["verge"] + N:
                    self.assertEqual(row["full"] + row["coarse_area"], 0)
                    self.assertEqual(row["mean_delta"], 0)
                    self.assertGreater(row["live"], 0)

    def test_stream_replay_and_distance(self):
        for cue in CUES:
            rows = spray(cue)
            np.testing.assert_array_equal(rows, spray(cue))
            self.assertLess(rows[0, :, 2].max(), N - 1)
            self.assertTrue(np.all((rows[1:, :, 2] > 0).any(axis=0)))
            for i in range(N):
                live = visible(rows, i, False)
                np.testing.assert_array_equal(visible(rows, i, True), live[live < FAR])
                self.assertTrue(np.all(rows[0, live, 2] > i))
                if i in (0, N - 1):
                    self.assertFalse(len(live))
            for i in (-1, N, 0.5, True):
                with self.assertRaises(ValueError):
                    visible(rows, i, False)
        self.assertGreater(
            spray("verge")[1:, :, 2].max(), 1.6 * spray("road")[1:, :, 2].max()
        )

    def test_grid_bounds_and_energy(self):
        grid = blocks(np.array([[0, 0, 0], [0.3, -0.2, 1.2]]), np.array([1.0, 2.0]))
        self.assertAlmostEqual(grid.sum(dtype="f8"), 3.0, places=6)
        self.assertAlmostEqual(reduce(grid).sum(dtype="f8") * 4, 3.0, places=6)
        self.assertAlmostEqual(interpolate(grid, 3).sum(dtype="f8"), 3.0, places=4)
        with self.assertRaises(ValueError):
            blocks(np.array([[9, 0, 1]]), np.array([1]))
        with self.assertRaises(ValueError):
            illuminate(grid, [1, 1, 0], [])

    def test_atlas_axes_and_clamp(self):
        a = np.zeros((HEIGHT, WIDTH, WIDTH), "f")
        for k in range(HEIGHT):
            a[k, 7, 13] = k + 1
        tile = pack(a)
        for k in range(HEIGHT):
            self.assertEqual(
                tile[7 + k // 8 * WIDTH, 13 + (k // 4 % 2) * WIDTH, k % 4],
                min(255, round(np.sqrt(k + 1) * 127.5)),
            )
        np.testing.assert_allclose(unpack(tile), np.minimum(4, a), atol=0.016)
        np.testing.assert_allclose(
            unpack_far(pack_far(a)),
            np.minimum(8, reduce(a)).transpose(2, 0, 1),
            atol=0.032,
        )
        for invalid in (-1, np.nan, np.inf):
            a[0, 0, 0] = invalid
            for f in (pack, pack_far):
                with self.assertRaises(ValueError):
                    f(a)
        with self.assertRaises(ValueError):
            unpack_far(tile)

    def test_plume_margin_and_timing(self):
        for cue in CUES:
            plume = Field(cue)
            for n in (0, 7, 26, 44, N - 1):
                g = plume.density(n)
                for tile in (unpack(pack(g)), unpack_far(pack_far(g))):
                    self.assertFalse(
                        tile[:, [0, -1], :].any() or tile[:, :, [0, -1]].any()
                    )
                    self.assertEqual(bool(tile.any()), n not in (0, N - 1))
                self.assertFalse(g[-1].any())
            with self.assertRaises(ValueError):
                plume.density(N)

    def test_landing_sound_tracks_visible_clods(self):
        for cue in CUES:
            rows = spray(cue).astype("f2").astype("f")
            track = landings(rows, cue, FRAMES * RATE // FPS)
            start = round((BEATS[cue] + rows[0, :, 2].min()) * RATE / FPS)
            end = round((BEATS[cue] + rows[0, :, 2].max()) * RATE / FPS) + RATE // 10
            self.assertTrue(np.all(np.isfinite(track)))
            self.assertFalse(track[:start].any() or track[end:].any())
            self.assertGreater(track.std(), 1)
            self.assertFalse(np.array_equal(*track.T))
            with self.assertRaises(ValueError):
                landings(rows, cue, 1)

    def test_deposits_persist_after_motion(self):
        for cue in CUES:
            mask = deposit(cue, spray(cue))
            self.assertFalse(mask[[0, -1]].any() or mask[:, [0, -1]].any())
            self.assertTrue(mask.any(axis=(0, 1)).all())
            projection = (np.s_[:, :], mask / 255)

            def at(age):
                rgb = np.ones_like(mask, dtype="f")
                mark(rgb, projection, age, cue == "verge")
                return rgb

            self.assertEqual(at(0).min(), 1)
            self.assertLess(at(8).min(), 0.7)
            np.testing.assert_array_equal(at(N), at(1000))
