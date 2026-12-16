"""CPU-only checks for the wreck fire handoff and private release."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deck_atlas as atlas
import deck_check as check
import deck_draw as draw
import deck_film as film
import deck_review as review
import deck_steel as steel
from deck_fire import HERE, OXIDE, digest


class Gas(TestCase):
    def test_seam_crosses_back_into_preroll(self):
        for layer, end in [("flame", 120), ("plume", 132)]:
            choices = [list(atlas.frames(layer, k)) for k in range(64)]
            self.assertEqual(
                [row[0][0] for row in choices], list(range(end - 63, end + 1))
            )
            self.assertEqual(choices[0], [(end - 63, 1.0)])
            self.assertEqual(choices[-1][-1][0], end - 64)
            self.assertGreater(choices[-1][-1][1], 0.98)
            for row in choices:
                self.assertAlmostEqual(sum(w for _, w in row), 1.0)
                self.assertTrue(all(1 <= f <= end and w > 0 for f, w in row))
        for layer, i in [("flame", -1), ("gas", 0), ("plume", 64)]:
            with self.assertRaises(ValueError):
                list(atlas.frames(layer, i))

    def test_guard_all_tile_edges_and_loop(self):
        y, x = np.ogrid[-48:48, -48:48]
        tiles = np.zeros((16, 96, 96, 4), "uint8")
        for i, tile in enumerate(tiles):
            tile[..., 3] = ((x - (i % 2)) ** 2 + y * y < 30**2) * 255
        check.validate(tiles)
        for i, j in ((5, 51), (-6, 47), (34, 5), (53, -6)):
            damaged = tiles.copy()
            damaged[1, i, j, 3] = 1
            with self.assertRaisesRegex(ValueError, "gutter"):
                check.validate(damaged)
        frozen = tiles.copy()
        frozen[0] = tiles[-1]
        with self.assertRaisesRegex(ValueError, "Frozen"):
            check.validate(frozen)
        tiles[:, 48:85, 18:78, 3] = 255
        with self.assertRaisesRegex(ValueError, "Straight"):
            check.validate(tiles)

    def test_pack_layout_and_steel(self):
        kit = json.loads((HERE / "wreck_fire.json").read_bytes())
        self.assertEqual(set(kit["sha256"]), check.LAYOUT)
        self.assertEqual(kit["sha256"]["oxide.png"], OXIDE)
        self.assertEqual([e["duration_s"] for e in kit["effects"]], [2.5, 5])
        self.assertEqual(
            [e["colour"] for e in kit["effects"]], ["linear emissive", "sRGB"]
        )
        self.assertEqual(
            kit["effects"][1]["data_linear"],
            ["wreck_plume_rlt.png", "wreck_plume_bbf.png"],
        )
        mask = steel.mask()
        self.assertEqual(mask.shape, (512, 512, 4))
        self.assertTrue((mask[..., 3] == 255).all())
        for axis in [0, 1]:
            edge = np.take(mask.astype("f"), [0, -1], axis=axis)
            self.assertLess(
                abs(np.diff(edge, axis=axis)).mean(),
                1.25 * abs(np.diff(mask.astype("f"), axis=axis)).mean(),
            )


class Camera(TestCase):
    def test_orientation_and_clock(self):
        r, t, b = draw.view_matrix(dict(matrix=np.eye(4)))
        axes = [r, -r, t, -t, -b, b]
        for sun, w in zip(axes, np.eye(6), strict=True):
            np.testing.assert_allclose(draw.weights(sun, r, t, b), w)
        self.assertAlmostEqual(draw.weights(r + t - b, r, t, b).sum(), 1.0, places=6)
        self.assertEqual(draw.frame_phase(0), (0, 32, 0))
        self.assertEqual(draw.frame_phase(127), (63, 31, 63))
        for col in zip(*(draw.frame_phase(i) for i in range(draw.COUNT)), strict=True):
            self.assertEqual(sorted(col), sorted(list(range(64)) * 2))
        for i in (-1, 128):
            with self.assertRaises(ValueError):
                draw.frame_phase(i)

    def test_hull_occludes_lower_pixels_without_push(self):
        c = draw.Court.__new__(draw.Court)
        c.eye = np.array([0.0, 0.0, 10.0])
        c.right, c.up, c.back = np.eye(3)
        c.focal = 120
        c.depth = np.full((1080, 1920), 15.0, dtype="f")
        c.depth[539:] = 9.9
        c.rgb = np.zeros((1080, 1920, 3), dtype="f")
        c.bounds = []
        c.foot = np.zeros(2)
        self.assertEqual(c.project(np.array([1.0, 1.0, 0.0])), (972, 528, 10, 12))
        tile = np.ones((32, 32, 4), dtype="f")
        c.layer(np.zeros(3), tile, 2.0)
        self.assertTrue(c.rgb[535, 960].all())
        self.assertFalse(c.rgb[540, 960].any())
        self.assertGreater(c.foot[1], 0.0)
        c.layer(np.zeros(3), tile, 2.0, push=True)
        self.assertTrue(c.rgb[540, 960].all())
        with self.assertRaises(ValueError):
            c.project(c.eye)
        np.testing.assert_allclose(
            draw.fog(np.array([2, 3, 3.08, 3.2]), 3, 0.16), [0, 0, 0.5, 1]
        )

    def test_minified_transparent_edges_do_not_glow(self):
        sample = np.ones((1, 2, 2, 4), "f")
        sample[:, 0, :, 3] = 0
        sample[:, 1, :, 1] = 0
        np.testing.assert_allclose(draw.mip(sample, 1).ravel(), [0.5, 0, 0.5, 0.5])

    def test_fire_bed(self):
        energy = np.ones(draw.COUNT)
        near = film.sound(40, energy)
        far = film.sound(150, energy)
        self.assertEqual(near.shape, (240000, 2))
        self.assertLess(far.std(), near.std() * 0.55)
        self.assertFalse(np.array_equal(near[:, 0], near[:, 1]))
        self.assertLess(film.sound(40, energy * 0.75).std(), near.std())
        for bad in (energy[:-1], energy * np.inf):
            with self.assertRaises(ValueError):
                film.sound(40, bad)


class Publication(TestCase):
    def test_html_and_media_agree(self):
        record = json.loads((HERE / "deck_review.json").read_bytes())
        self.assertEqual(len(record["media"]), 9)
        self.assertEqual(
            sha256(review.page(record["media"])).hexdigest(), record["html"]
        )
        pins = record["media"]
        for bad in [
            {},
            dict.fromkeys(pins, "0" * 64),
            {**pins, review.COVER: "</script>"},
        ]:
            with self.assertRaises(ValueError):
                review.page(bad)

    def test_failed_reader_explains_cause(self):
        folder = Path("example")
        for failure, reason in [
            (subprocess.TimeoutExpired(["reader"], 30), "timed out"),
            (subprocess.CalledProcessError(1, ["reader"]), "could not read"),
            (OSError("missing"), "could not read"),
        ]:
            with patch.object(subprocess, "check_output", side_effect=failure) as child:
                with self.assertRaisesRegex(RuntimeError, reason):
                    review.check_reader(folder, {})
                self.assertEqual(child.call_args.kwargs["timeout"], 30)
        with patch.object(subprocess, "check_output", return_value=b"broken"):
            with self.assertRaisesRegex(RuntimeError, "Invalid JSON"):
                review.check_reader(folder, {})
        with patch.object(sys, "version_info", (3, 11)):
            with self.assertRaisesRegex(RuntimeError, "Python 3.12"):
                review.read_media(folder)

    def test_refresh_never_changes_release_bytes(self):
        with TemporaryDirectory() as work:
            root = Path(work).resolve()
            source = root / "light"
            source.mkdir()
            for name in review.FILES:
                (source / name).write_bytes(name.encode())
            pins = {name: digest(source / name) for name in review.FILES}
            (source / review.COVER).write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                review.snapshot(root, pins)
            self.assertFalse((root / "review").exists())
            (source / review.COVER).write_bytes(review.COVER.encode())
            dest = review.snapshot(root, pins)
            review.check_reader(dest, pins)
            extra = dest / "unreviewed.mp4"
            extra.write_bytes(b"surprise")
            with self.assertRaisesRegex(ValueError, "Unexpected release contents"):
                review.snapshot(root, pins)
            extra.unlink()
            (source / review.COVER).write_bytes(b"changed later")
            review.snapshot(root, pins)
            self.assertEqual(digest(dest / review.COVER), pins[review.COVER])
            (dest / review.COVER).write_bytes(b"bad")
            with self.assertRaises(ValueError):
                review.snapshot(root, pins)
            with patch.object(review, "HERE", root / "tools/art/court"):
                with self.assertRaises(ValueError):
                    review.gallery(root)
