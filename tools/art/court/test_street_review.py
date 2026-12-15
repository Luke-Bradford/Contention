"""Check the gallery release boundary without any private media."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

import street_review as review


class Links(TestCase):
    def test_release(self):
        media = json.loads((review.HERE / "street_review.json").read_bytes())
        self.assertEqual(set(media), {"40.mp4", "150.mp4"})
        self.assertEqual(len(set(media.values())), 2)
        for pin in media.values():
            self.assertRegex(pin, "^[0-9a-f]{64}$")

    def test_reject_gap(self):
        # The plate before the roof slips is required even at tactical height.
        def inspect(path, size):
            if path.stem == "0095":
                raise ValueError("missing 95")

        with patch.object(review, "check", side_effect=inspect):
            for h in (40, 150):
                with self.assertRaisesRegex(ValueError, "missing 95"):
                    review.sequence(Path("render"), h)

    def test_atomic_pair(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "Court/Organic/StreetDamage"
            root.mkdir(parents=True)
            site = Path(directory) / "Art"
            site.mkdir()
            (site / "index.html").write_bytes(b"gallery")
            target = site / "street-damage.html"
            target.write_bytes(b"prior")

            def fake(root, dest, height, *args):
                (dest / f"{height}.mp4").write_bytes(str(height).encode())
                if height == 150:
                    raise ValueError("bad film")

            with (
                patch.object(review, "verify"),
                patch.object(review, "save_audio"),
                patch.object(review, "movie", side_effect=fake),
            ):
                with self.assertRaisesRegex(ValueError, "bad film"):
                    review.encode(root, root, "ffmpeg")
                self.assertFalse((root / "review").exists())
                self.assertEqual(list(root.iterdir()), [])
            (root / "review").mkdir()
            for h in (40, 150):
                (root / "review" / f"{h}.mp4").write_bytes(str(h).encode())
            with patch.object(review, "verify"):
                with self.assertRaisesRegex(ValueError, "Changed review media"):
                    review.publish(root)
                self.assertEqual(target.read_bytes(), b"prior")
                self.assertEqual((site / "index.html").read_bytes(), b"gallery")
                pins = json.loads((review.HERE / "street_review.json").read_bytes())
                with patch.object(
                    review,
                    "sha",
                    side_effect=lambda p: (
                        pins[p.name]
                        if p.name in pins
                        else sha256(p.read_bytes()).hexdigest()
                    ),
                ):
                    review.publish(root)
                page = target.read_text(encoding="utf8")
                self.assertIn(
                    "const streetMedia=" + json.dumps(pins, sort_keys=True) + ";", page
                )
                self.assertEqual(page.count('href="index.html"'), 2)
                self.assertNotIn("__FPS__", page)
                self.assertNotIn("__AFTER__", page)
                self.assertIn(f'data-frame="{review.FRAMES - 2}"', page)
