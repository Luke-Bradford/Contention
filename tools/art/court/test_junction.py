"""The public checks use no installed assets, Blender libraries or ffmpeg."""

from hashlib import sha256
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import junction_clock as clk
import junction_audio as sound
import junction_air as air
import junction_review as film


class Junction(TestCase):
    def test_clock(self):
        cues = clk.trace()
        self.assertEqual(len(cues), 11)
        self.assertEqual(
            [e["contact"] for e in cues],
            [26, 30, 35, 44, 55, 72, 82, 104, 128, 145, 161],
        )
        self.assertEqual(len(cues), len(air.ENERGY))
        self.assertEqual(min(e["departure"] for e in cues), air.FIRST)
        self.assertTrue(
            all(0 < e["departure"] < e["contact"] < clk.COUNT for e in cues)
        )
        self.assertTrue(
            all(np.linalg.norm(np.subtract(e["to_m"], e["from_m"])) > 1 for e in cues)
        )
        self.assertEqual(clk.COUNT, clk.FPS * 11)
        self.assertEqual(sound.N, 11 * 48000)
        self.assertTrue(clk.COUNT > air.COOL > air.LAST)
        self.assertEqual(len(film.FILES), 18)
        self.assertEqual(len(set(clk.beats())), 11)

    def test_reject_changed_event(self):
        source = json.loads((clk.HERE / "junction_take.json").read_bytes())
        for key, bad in (
            ("group", "cab"),
            ("departure", -1),
            ("to_m", [1, 2]),
            ("from_m", [float("nan")] * 3),
        ):
            with self.subTest(key):
                malformed = {
                    **source,
                    "events": [
                        {**source["events"][0], key: bad},
                        *source["events"][1:],
                    ],
                }
                with patch.object(
                    Path, "read_bytes", return_value=json.dumps(malformed).encode()
                ):
                    with self.assertRaises(ValueError):
                        clk.trace()

    def test_motion(self):
        x = np.array([clk.roll(f) for f in range(clk.COUNT)])
        stop = clk.CAB[-1]
        self.assertTrue(np.all(np.diff(x[: stop + 1]) > 0))
        np.testing.assert_array_equal(x[stop:], 0)
        self.assertAlmostEqual(x[clk.TRUCK - 23], -10.9)
        self.assertLess(np.abs(np.diff(x, 2)).max(), 0.005)
        for f in clk.CAB:
            self.assertEqual(clk.released(f, f), x[f])
            self.assertAlmostEqual(
                clk.released(f + 28, f), clk.released(clk.COUNT - 1, f)
            )

    def test_sample_locations(self):
        # A flash outside the local window cannot validate a blank impact.
        for h in clk.VIEWS:
            for event in clk.trace():
                for point in (event["from_m"], event["to_m"]):
                    x, y = film.screen(point, h)
                    pixels = np.zeros((2, 180, 320))
                    pixels[1, 0, 0] = 255
                    self.assertEqual(film.local_change(pixels, 1, point, h), 0)
                    pixels[1, y, x] = 30
                    self.assertEqual(film.local_change(pixels, 1, point, h), 30)
                    if h == 150:
                        left, top, w, t = clk.REGION
                        self.assertTrue(
                            left + 18 < x * 4 < left + w - 18
                            and top + 18 < y * 4 < top + t - 18
                        )

    def test_flow(self):
        plumes = list(air.plumes())
        self.assertGreater(len(plumes), 66)
        for birth, p, velocity, size, life, strength, _, flat in plumes:
            self.assertTrue(np.all(np.isfinite(velocity)))
            self.assertTrue(np.all(p > air.CORNER))
            self.assertTrue(
                np.all(p < np.array(air.CORNER) + np.array(air.SHAPE) * 0.055)
            )
            self.assertTrue(air.FIRST <= birth < birth + life * clk.FPS < air.LAST)
            self.assertGreater(min(size, strength, flat), 0)

    def test_engine_join(self):
        raw = np.linspace(-0.5, 0.5, sound.RATE)
        over = sound.engine_loop(raw, np.arange(3 * sound.RATE))
        self.assertLess(abs(np.diff(over)).max(), 0.0001)
        with self.assertRaises(ValueError):
            sound.engine_loop(raw[:25], np.arange(sound.RATE))

    def test_aftermath(self):
        stills = {("sun", name): np.zeros((180, 320)) for name in film.MOMENTS}
        stills["sun", "before"] += 20
        with self.assertRaises(ValueError):
            film.aftermath(stills, "sun", 150)
        x, y = film.screen(clk.trace()[-1]["to_m"], 150)
        stills["sun", "fire"][y, x] = 120
        film.aftermath(stills, "sun", 150)
        for event in clk.trace():
            if event["group"] == "street":
                x, y = film.screen(event["to_m"], 150)
                area = np.s_[y - 2 : y + 3, x - 2 : x + 3]
                stills["sun", "before"][area] = 0
                with self.assertRaises(ValueError):
                    film.aftermath(stills, "sun", 150)
                stills["sun", "before"][area] = 20

    def test_publication_location(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            saved = repo / "Saved"
            expected = saved / "Court/Organic/Junction"
            expected.mkdir(parents=True)
            site = saved / "Art"
            site.mkdir()
            for name in ("index.html", "latest.js"):
                (site / name).touch()
            for code in (repo, saved / "Court/916-junction"):
                with patch.object(film, "HERE", code / "tools/art/court"):
                    self.assertEqual(film.site_for(expected), site)
                    for bad in (
                        repo,
                        saved / "Court/Organic/Other",
                        repo / "wrong/Saved/Court/Organic/Junction",
                    ):
                        with self.assertRaises(ValueError):
                            film.site_for(bad)

    def test_linked_gallery_is_refused(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            root = repo / "Saved/Court/Organic/Junction"
            root.mkdir(parents=True)
            target = repo / "external"
            target.mkdir()
            for name in ("index.html", "latest.js"):
                (target / name).touch()
            link = repo / "Saved/Art"
            if sys.platform == "win32":
                # A real Windows directory junction needs no symlink privilege.
                from _winapi import CreateJunction

                CreateJunction(str(target), str(link))
            else:
                link.symlink_to(target, target_is_directory=True)
            self.assertTrue((link / "index.html").is_file())
            self.assertEqual(link.resolve(), target)
            with patch.object(film, "HERE", repo / "tools/art/court"):
                with self.assertRaises(ValueError):
                    film.site_for(root)

    def test_still_metadata(self):
        # A transposed frame would pass a byte-count check.
        for w, h in [(720, 1280), (1280, 720)]:
            probe = json.dumps(
                {"streams": [dict(codec_name="webp", width=w, height=h)]}
            ).encode()
            with patch.object(film.subprocess, "check_output", return_value=probe):
                if w == 1280:
                    film.check_still("sample.webp", "ffmpeg")
                else:
                    with self.assertRaises(ValueError):
                        film.check_still("sample.webp", "ffmpeg")

    def test_published_record(self):
        record = json.loads((clk.HERE / "junction_review.json").read_bytes())
        self.assertEqual(set(record["media"]), film.FILES)
        for pin in record["media"].values():
            self.assertRegex(pin, "^[0-9a-f]{64}$")
        self.assertEqual(sha256(film.page(record["media"])).hexdigest(), record["html"])

    def test_page(self):
        files = dict.fromkeys(film.FILES, "0" * 64)
        page = film.page(files).decode()
        self.assertNotIn("__MEDIA__", page)
        self.assertEqual(page.count('href="index.html"'), 2)
        for event in clk.trace():
            self.assertIn(event["contact"], range(clk.COUNT))
        del files["150.mp4"]
        with self.assertRaises(ValueError):
            film.page(files)
        files["150.mp4"] = "0" * 64
        del files["sun40-fire.webp"]
        with self.assertRaises(ValueError):
            film.page(files)
