"""Synthetic checks for the shared player, timed cues and all-or-nothing release."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import armour_review as review


class Review(TestCase):
    def test_release(self):
        media = json.loads((review.HERE / "armour_review.json").read_bytes())
        self.assertEqual(set(media), review.FILMS)
        self.assertEqual(len(set(media.values())), 3)
        for pin in media.values():
            self.assertRegex(pin, "^[a-f0-9]{64}$")
        trucks = json.loads((review.HERE / "exchange_review.json").read_bytes())
        html = review.page(media, trucks)
        for pin in list(media.values()) + list(trucks.values()):
            self.assertEqual(html.count(pin.encode()), 1)
        self.assertEqual(html.count(b'href="index.html"'), 2)
        self.assertIn(b"const fps=24, truckCount=180;", html)
        self.assertIn(b"label:'Armour',count:168", html)

    def test_views(self):
        for view, folder in review.FOLDERS.items():
            root = Path("study")
            with patch.object(review, "check_image") as check:
                files, background = review.source_frames(root, view)
            self.assertEqual(files, [root / folder / f"{i:04}.png" for i in range(168)])
            size = (1280, 720)
            if view == "150":
                self.assertEqual(background, (root / "wide/wide.png", 350, 150))
                check.assert_any_call(background[0], size)
                size = (580, 360)
            else:
                self.assertIsNone(background)
            check.assert_any_call(files[-1], size)

            def missing(path, _):
                if path.stem == "0082":
                    raise ValueError("Gap at 82")

            with patch.object(review, "check_image", side_effect=missing):
                with self.assertRaisesRegex(ValueError, "Gap at 82"):
                    review.source_frames(root, view)

    def test_cues(self):
        for view, (source, transit, arrival) in review.WINDOWS.items():
            frames = np.zeros((review.COUNT, 500, 1100), np.uint8)
            boxes = [source, transit, arrival]
            for hit, lead in zip(review.HITS, review.LEAD, strict=True):
                for i, b in enumerate(
                    [source] + [transit] * (lead - 1) + [arrival], hit - lead
                ):
                    frames[i, b[1], b[0] + i % 2] = 220

            def sample(_, movie, args):
                crop = args[args.index("-vf") + 1].split(",")[0]
                w, h, x, y = map(int, crop.removeprefix("crop=").split(":"))
                return frames[:, y : y + h, x : x + w].tobytes()

            with patch.object(review, "decode", side_effect=sample):
                review.picture_check("ffmpeg", "film", view)
                # A static highlight cannot stand in for a missing contact.
                for i, b in zip([79, 80, 82], boxes, strict=True):
                    save = frames[i].copy()
                    frames[i] = 0
                    frames[:, b[1] + 1, b[0] + 3] = 255
                    with self.assertRaisesRegex(ValueError, "79 to 82"):
                        review.picture_check("ffmpeg", "film", view)
                    frames[i] = save

    def test_sound_offset_and_clip(self):
        mix = (
            np.random.default_rng(916)
            .uniform(-0.6, 0.6, (review.audio.FRAMES, 2))
            .astype("<f4")
        )
        for bad in (mix[100:], np.roll(mix, 2000, axis=0), mix[:, ::-1], 2 * mix):
            with patch.object(review, "decode", return_value=bad.tobytes()):
                with self.assertRaises(ValueError):
                    review.sound_check("ffmpeg", Path("film"), mix)

    def test_last_angle_failure_leaves_no_partial_release(self):
        def render(root, stage, view, *_):
            (stage / ("armour" + view + ".mp4")).write_bytes(b"0000ftyp")
            if view == "detail":
                raise RuntimeError("Close camera failed")

        with (
            TemporaryDirectory() as tmp,
            patch.object(review, "verify"),
            patch.object(review, "sheets"),
            patch.object(review.audio, "bank"),
            patch.object(review, "movie", side_effect=render),
        ):
            root = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "Close camera"):
                review.encode(root, root, "ffmpeg")
            self.assertEqual(list(root.iterdir()), [])
            dest = root / "review"
            dest.mkdir()
            (dest / "armour40.mp4").write_bytes(b"previous")
            with self.assertRaises(FileExistsError):
                review.encode(root, root, "ffmpeg")
            self.assertEqual((dest / "armour40.mp4").read_bytes(), b"previous")

    def test_stale_angle_preserves_page(self):
        def checked(folder, names, pins):
            if pins == "armour_review":
                raise ValueError("Different film release")
            return {}

        with (
            TemporaryDirectory() as tmp,
            patch.object(review, "verify"),
            patch.object(review, "sheets"),
            patch.object(review, "digest", return_value=review.CLOSE),
            patch.object(review, "checked", side_effect=checked),
        ):
            base = Path(tmp).resolve()
            site = base / "Art"
            site.mkdir()
            (site / "index.html").touch()
            old = site / "vehicles.html"
            old.write_bytes(b"prior")
            with self.assertRaisesRegex(ValueError, "Different film release"):
                review.publish(base / "Court/Organic/Armour")
            self.assertEqual(old.read_bytes(), b"prior")
