"""Check the film handoff and review gate without a renderer or private footage."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import exchange_proof as proof
import exchange_review as review


class Comparison(TestCase):
    def test_pins(self):
        media = json.loads((review.HERE / "exchange_review.json").read_bytes())
        self.assertEqual(set(media), review.FILMS)
        self.assertEqual(len(set(media.values())), 4)
        for pin in media.values():
            self.assertRegex(pin, "^[a-f0-9]{64}$")

    def test_approach_and_gap(self):
        root = Path("render")
        for h in review.SIZES:
            with patch.object(review, "check_image"):
                a, b = (review.frames(root, take, h) for take in review.TAKES)
                self.assertEqual(len(a), 180)
                self.assertEqual(a[:58], b[:58])
                self.assertFalse(set(a[58:]).intersection(b))

            def missing(path, size):
                if path.stem == "0095":
                    raise ValueError("missing 95")

            with patch.object(review, "check_image", side_effect=missing):
                for take in review.TAKES:
                    with self.assertRaisesRegex(ValueError, "missing 95"):
                        review.frames(root, take, h)

    def test_decoded_cue_and_mix(self):
        # The proof reads decoded luma in the selected street crop and both PCM channels.
        cue = {"cues": [dict(departure=70, contact=73, visible_on="road")]}
        box, source, travel, _, road = proof.VIEWS[150]
        x, y, end, bottom = box
        frames = np.zeros((review.COUNT, bottom - y, end - x), np.uint8)
        for index, view in enumerate((source, travel, travel, road), 70):
            frames[index, view[1] - y, view[0] - x] = 230
        rng = np.random.default_rng(916)
        pcm = rng.uniform(-0.65, 0.65, (proof.SAMPLES, 2)).astype("<f4")

        def check(track):
            with (
                patch.object(proof, "inspect"),
                patch.object(
                    proof, "decode", side_effect=[track.tobytes(), frames.tobytes()]
                ),
            ):
                proof.measure("ffmpeg", Path("test.mp4"), cue, 150, pcm)

        check(pcm)
        with self.assertRaisesRegex(ValueError, "synchronization"):
            check(np.roll(pcm, proof.RATE // review.FPS, axis=0))
        frames[71] = 0
        with self.assertRaisesRegex(ValueError, "Missing cue"):
            check(pcm)

    def test_failed_final_film(self):
        def movie(root, ffmpeg, track, dest, take, height):
            dest.write_bytes(b"film")
            if take == "moving" and height == 150:
                raise ValueError("bad film")

        with (
            TemporaryDirectory() as tmp,
            patch.object(
                review, "check_inputs", return_value=dict.fromkeys(review.TAKES)
            ),
            patch.object(review, "read_bank"),
            patch.object(review, "mix"),
            patch.object(
                review, "write", side_effect=lambda path, pcm: path.write_bytes(b"pcm")
            ),
            patch.object(review, "film", side_effect=movie),
        ):
            folder = Path(tmp)
            with self.assertRaisesRegex(ValueError, "bad film"):
                review.encode(folder, folder, "ffmpeg")
            self.assertEqual(list(folder.iterdir()), [])
            (folder / "review").mkdir()
            with self.assertRaises(FileExistsError):
                review.encode(folder, folder, "ffmpeg")

    def test_requires_detail_and_all_four_films_before_replacing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "Court/Organic/Exchange"
            site = root.parents[2] / "Art"
            (root / "review").mkdir(parents=True)
            site.mkdir()
            (site / "index.html").write_bytes(b"gallery")
            (site / "cab-fire.html").write_bytes(b"cab")
            tile = site / "exchange.html"
            tile.write_bytes(b"old")

            def hashes(folder, names):
                source = {
                    "Bodywork": "bodywork",
                    "CabFire": "cab",
                    "Exchange": "exchange",
                }[folder.parent.name]
                return json.loads(
                    (review.HERE / (source + "_review.json")).read_bytes()
                )

            with (
                patch.object(review, "check_inputs"),
                patch.object(review, "hashes", side_effect=hashes),
            ):
                with self.assertRaisesRegex(ValueError, "close study"):
                    review.publish(root)
                with patch.object(review, "CLOSE", sha256(b"cab").hexdigest()):

                    def stale(folder, names):
                        media = hashes(folder, names)
                        if names == review.FILMS:
                            media["moving150.mp4"] = "wrong"
                        return media

                    with patch.object(review, "hashes", side_effect=stale):
                        with self.assertRaisesRegex(ValueError, "film revision"):
                            review.publish(root)
                        self.assertEqual(tile.read_bytes(), b"old")
                    review.publish(root)
            page = tile.read_text(encoding="utf8")
            self.assertIn(
                "const exchangeMedia="
                + json.dumps(hashes(root / "review", review.FILMS), sort_keys=True)
                + ";",
                page,
            )
            self.assertNotIn("__FPS__", page)
            self.assertEqual(page.count('href="index.html"'), 2)
            self.assertEqual(page.count('href="cab-fire.html"'), 1)
            self.assertEqual((site / "index.html").read_bytes(), b"gallery")
