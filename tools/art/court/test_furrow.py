"""Check the field treatment at the source map's actual texel spacing."""

import json
import hashlib
import unittest
from pathlib import Path
import numpy as np

from furrow import boundaries, export, ground
from vale_map_digest import map_digests
from vale_ground import bands


class Fields(unittest.TestCase):
    def setUp(self):
        self.y, self.x = np.indices((120, 460), dtype="f") * 0.25
        self.marks = np.zeros(self.x.shape + (3,), np.uint8)
        self.parcels = np.full_like(self.marks, 125)
        self.angle = np.zeros_like(self.x)
        self.owner = np.full(self.x.shape, 14, dtype=np.uint8)
        self.inside = np.ones_like(self.x)
        self.original = np.full_like(self.x, np.nan)

    def bake(self, code, sl=slice(None)):
        return ground(
            self.x[sl],
            self.y[sl],
            self.parcels[sl],
            self.marks[sl],
            self.angle[sl],
            np.full(self.x[sl].shape, code, dtype=np.uint8),
            self.owner[sl],
            self.inside[sl],
            self.original[sl],
        )

    def test_wet_and_worn_surfaces_keep_their_colour_and_mix(self):
        self.original.fill(0.17)
        self.marks[::2, :, 1] = 125
        self.marks[1::2, :, 2] = 90
        before = bands(self.x, self.y, self.parcels, self.marks, self.original)
        for code in (1, 2, 3, 4):
            for old, new in zip(before, self.bake(code), strict=True):
                np.testing.assert_array_equal(old, new)

    def test_crop_and_direction(self):
        greens, soil = self.bake(1)
        harvested, stubble = self.bake(2)
        earth, plough = self.bake(3)
        grass, idle = self.bake(4)
        self.assertLess(soil[..., 1].mean(), stubble[..., 1].mean())
        self.assertLess(stubble[..., 1].mean(), plough[..., 1].mean())
        self.assertLess(idle[..., 1].mean(), plough[..., 1].mean() * 0.3)
        self.assertGreater(greens[..., 1].mean(), greens[..., 0].mean())
        self.assertLess(earth.mean(), harvested.mean())
        self.assertLess(grass.mean(), harvested.mean())
        self.angle.fill(np.pi / 2)
        self.assertGreater(np.abs(self.bake(1)[0].astype(float) - greens).mean(), 4)

    def test_no_bake_seam(self):
        self.angle.fill(0.385)
        for code in (1, 2, 3, 4):
            whole = self.bake(code)
            front = self.bake(code, slice(None, 96))
            back = self.bake(code, slice(96, None))
            for combined, a, b in zip(whole, front, back, strict=True):
                np.testing.assert_array_equal(combined, np.vstack((a, b)))

    def test_outside_fields_keeps_rows_on_beds(self):
        self.original[10:18, 34:98] = 1.2
        self.marks[..., 0] = 54
        before = bands(self.x, self.y, self.parcels, self.marks, self.original)
        for a, b in zip(before, self.bake(0), strict=True):
            np.testing.assert_array_equal(a, b)

    def test_reject_stale_or_overwriting_delivery(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "map.json"
            source.write_bytes(b'{"id":"brodek_vale"}')
            (folder / "edges.json").write_text('{"map_sha256":"stale"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "edge masks"):
                export(folder, source, folder / "missing")
            self.assertFalse((folder / "missing").exists())
            with self.assertRaises(FileExistsError):
                export(folder, source, folder)

    def test_reject_changed_crop_plan(self):
        field = {"id": "strip_0", "class": "field", "polygon": [[0, 0], [1, 0], [0, 1]]}
        with self.assertRaisesRegex(ValueError, "crop allocation"):
            boundaries({"terrain": [field]})

    def test_either_map_line_ending(self):
        alternatives = (b"west\nlane\n", b"west\r\nlane\r\n")
        expected = {hashlib.sha256(data).hexdigest() for data in alternatives}
        for checkout in alternatives:
            self.assertEqual(set(map_digests(checkout)), expected)

    def test_mixed_checkout_keeps_its_record(self):
        mixed = b"west\nlane\r\n"
        records = map_digests(mixed)
        self.assertEqual(records[0], hashlib.sha256(b"west\nlane\n").hexdigest())
        self.assertIn(hashlib.sha256(mixed).hexdigest(), records)

    def test_gallery_with_missing_and_complete_field_sets(self):
        for key in ("Furrow", "Tread", "Reed", "Pannier", "Alder", "Till", "Passage", "Rivet"):
            with self.subTest(comparison=key):
                self.check_comparison(key)

    def check_comparison(self, key):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        import gallery

        names = [name for name, _ in gallery.PLAYBACK if name.startswith("playback/" + key)]
        self.assertEqual(len(names), 2 if key == "Rivet" else 4)
        # Exercise publication with small local files, without redistributing the private renders.
        payload = {name: name.encode("utf8") for name in names}
        pins = tuple((name, hashlib.sha256(data).hexdigest()) for name, data in payload.items())
        template = (gallery.HERE / "gallery.html").read_bytes()
        with TemporaryDirectory() as tmp, patch.object(gallery, "PLAYBACK", pins):
            folder = Path(tmp)
            (folder / "playback").mkdir()
            for count in range(len(names) + 1):
                if count:
                    name = names[count - 1]
                    (folder / name).write_bytes(payload[name])
                # Start with stale entries. The viewer requires the whole set.
                gallery.publish({"items": [], "featured": [], "reviews": names}, folder)
                data = gallery.decode((folder / "latest.js").read_bytes(), template)
                self.assertEqual(data["reviews"], names[:count])
                self.assertTrue((folder / "index.html").is_file())

    def test_current_map(self):
        p = Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json"
        owner, margin, bearings, kind = boundaries(json.loads(p.read_bytes()))
        self.assertEqual(set(np.unique(owner)), set(range(25)))
        self.assertEqual(set(kind), set(range(5)))
        self.assertTrue(np.isfinite(bearings).all())
        self.assertEqual(margin[owner == 0].min(), 0)
        self.assertEqual(kind[12], 4)
        release = json.loads(Path(__file__).with_name("furrow_release.json").read_bytes())
        self.assertIn(release["map_sha256"], map_digests(p.read_bytes()))
        for key in ("albedo", "substrate"):
            row = release[key]
            self.assertRegex(row["sha256"], r"^[a-f0-9]{64}$")
            self.assertEqual(row["file"], f"{key}-{row['sha256'][:16]}.png")
