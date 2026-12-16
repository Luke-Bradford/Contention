"""Art-only regression tests with a synthetic upper trim fixture."""

from pathlib import Path
import sys
from unittest import TestCase

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shear_body import folded, coat, LAST, CONTACT, SIDE, IDS


def trim():
    base = np.array([[0.7, -0.4, 0.04], [0, -0.4, 0.04], [0.7, 0, 0.04], [0, 0, 0.04]])
    section = np.concatenate([base, base - [0, 0, 0.04]])
    return np.concatenate([section + [x, 0, 0] for x in (-0.72, 0, 0.72)])


class Court(TestCase):
    def test_bend(self):
        p = trim()
        self.assertEqual(len(set(IDS)), len(p))
        np.testing.assert_array_equal(folded(p, CONTACT - 1), p)
        np.testing.assert_array_equal(folded(p, CONTACT), p)
        end = folded(p, LAST)
        np.testing.assert_array_equal(folded(p, 320), end)
        self.assertEqual(len(set(np.round(end[::8, 2], 3))), 3)
        self.assertGreater(folded(p, CONTACT + 4)[8, 1], end[8, 1])
        for f in range(CONTACT, LAST + 1):
            out = folded(p, f)
            for i in (0, 8, 16):
                np.testing.assert_allclose(
                    out[i + 2 : i + 4], p[i + 2 : i + 4], atol=1e-10
                )

                def distances(x):
                    a = x[i : i + 8]
                    return np.linalg.norm(a[None] - a[:, None], axis=-1)

                np.testing.assert_allclose(distances(out), distances(p), atol=1e-10)
        np.testing.assert_array_equal(p, trim())
        for invalid in (p[:-1], p * 2, np.zeros_like(p), np.full_like(p, np.nan)):
            with self.assertRaises(ValueError):
                folded(invalid, LAST)

    def test_paint(self):
        pixels = coat()
        self.assertEqual(pixels.shape, (SIDE, SIDE, 3))
        self.assertTrue(np.isfinite(pixels).all())
        self.assertTrue((pixels.max(axis=(0, 1)) > 0.7).all())
        self.assertTrue(pixels.min() >= 0 and pixels.max() <= 1)
        self.assertFalse(pixels[[0, -1]].any() or pixels[:, [0, -1]].any())
        self.assertLess(pixels[:, :, 2].sum(), pixels[:, :, 0].sum() / 5)

    def test_advected_field(self):
        from shear_air import CUES, solve, field, seeds, WIDTH, HEIGHT
        from shear_draw import billow

        for cue in CUES:
            series = solve(cue)
            self.assertFalse(next(series).any())
            plane = next(series)
            self.assertEqual(plane.shape, (HEIGHT, WIDTH, WIDTH))
            self.assertTrue(plane.max() > 1)
            self.assertFalse(
                plane[-1].any() or plane[:, :, [0, -1]].any() or plane[:, [0, -1]].any()
            )
        with self.assertRaises(ValueError):
            seeds("invalid")
        edge = field(
            np.array([[0.1, -31, 2.0], [7.88, 0, 1.0], [0, 0, 9.0]]), np.ones(3)
        )
        self.assertFalse(edge.any())
        a = plane[2]
        variant = billow(a, 1.12, 11)
        self.assertTrue(np.isfinite(variant).all() and variant.min() >= 0)
        self.assertAlmostEqual(float(variant.sum() / a.sum()), 1.0, places=5)
        self.assertFalse(np.array_equal(variant, a))
        self.assertFalse(np.array_equal(variant, billow(a, 1.12, 16)))

    def test_lighting(self):
        from shear_draw import sources, lighting
        from aftermath_clock import LANDINGS

        def scuffs(f):
            return [p for key, _, p, _ in sources(f) if key == "scuff"]

        self.assertEqual(len(scuffs(min(LANDINGS) - 1)), 0)
        self.assertEqual(len(scuffs(min(LANDINGS))), 1)
        p, q = scuffs(max(LANDINGS))
        self.assertGreater(np.linalg.norm(p - q), 3)
        self.assertEqual(len(scuffs(max(LANDINGS) + 15)), 0)
        y, x = np.indices((3, 3))

        def tones(age):
            return lighting(x + 62.5, y + 62.5, 1.25, np.ones_like(y), False, age)

        self.assertGreater(tones(1)[1, 1, 0], tones(4)[1, 1, 0])
        np.testing.assert_array_equal(tones(4), tones(5))

    def test_measures(self):
        from shear_movie import measures
        from aftermath_clock import START, END, LANDINGS

        data = [
            dict(frame=f, plane_pixels=100, cloud_pixels=3, foreground_pixels=4)
            for f in range(START, END)
        ]
        self.assertEqual(
            [r["frame"] for r in measures(data)["landing"]], sorted(LANDINGS)
        )
        with self.assertRaises(ValueError):
            measures(data[:-1])
        data[LANDINGS[0] - START]["foreground_pixels"] = 0
        with self.assertRaises(ValueError):
            measures(data)

    def test_candidate_extent(self):
        import json
        from hashlib import sha256
        from shear_budget import PIN, packed, burst
        from shear_kit import MANIFEST

        rec = json.loads(PIN.read_bytes())
        kit = json.loads(MANIFEST.read_bytes())
        self.assertEqual(len(burst()), 30)
        self.assertEqual(len({tuple(p) for _, p in burst()}), 30)
        self.assertEqual(rec["order"], ["wake", "soot"])
        for cue, pin in rec["source_sha256"].items():
            self.assertEqual(pin, kit["sha256"][cue + "_far.png"])
        for key in ("40", "150"):
            stats = rec["area"][key]["thirty"]
            self.assertLess(stats["trimmed"]["peak"], stats["full"]["peak"])
        bounds = rec["boxes"]
        raw = packed(bounds)
        self.assertEqual(len(raw), 2048)
        self.assertEqual(sha256(raw).hexdigest(), rec["u8_sha256"])
        for rect in [[0, 0, 12, 14], [14, 8, 14, 13], [3, 6, 64, 9]]:
            bounds["wake"][4][:4] = rect
            with self.assertRaises(ValueError):
                packed(bounds)

    def test_comparison(self):
        from shear_review import page, MEDIA, references, landing
        from junction_review import screen
        from aftermath_clock import LEAD_XYZ

        pins = {name: "1" * 64 for name in MEDIA}
        player = page(pins)
        self.assertNotIn(b"__SHEAR__", player)
        self.assertEqual(player.count(b"const shearMedia="), 1)
        self.assertEqual(len(references()), 38)
        for name in ("40.mp4", "150.mp4"):
            self.assertIn(name, references())
            self.assertIn(name, MEDIA)
        pins.pop("150.mp4")
        with self.assertRaises(ValueError):
            page(pins)
        a = np.zeros((72, 180, 320), "u1")
        with self.assertRaises(ValueError):
            landing(a, a, 40)
        x, y = screen(LEAD_XYZ, 40)
        b = a.copy()
        b[24:26, y - 8 : y + 8, x - 8 : x + 8] = 255
        landing(a, b, 40)

    def test_duplicate_names(self):
        from shear_review import check_distinct

        before = {"40.mp4": "a", "40_sun_bend_parked.webp": "b"}
        now = {"40.mp4": "c", "40_revised.webp": "b"}
        check_distinct(now, before)
        with self.assertRaisesRegex(
            ValueError, "Aftermath/40[.]mp4 and Shear/40[.]mp4"
        ):
            check_distinct({**now, "40.mp4": "a"}, before)
        with self.assertRaisesRegex(ValueError, "40_earlier.*40_revised"):
            check_distinct({**now, "40_earlier.webp": "b"}, before)

    def test_preview_update(self):
        from tempfile import TemporaryDirectory
        from shear_review import stage_still, cover
        from PIL import UnidentifiedImageError

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            dest = folder / "installed.webp"
            dest.write_bytes(b"previous")
            with self.assertRaises(UnidentifiedImageError):
                stage_still(dest, b"partial")
            self.assertEqual(list(folder.iterdir()), [dest])
            self.assertEqual(dest.read_bytes(), b"previous")
            with self.assertRaises(ValueError):
                cover(folder, None, 41)
