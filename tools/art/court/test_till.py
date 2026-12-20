"""Synthetic field shapes exercise turn spacing, crop damage boundaries and repeatability."""

from pathlib import Path
import json
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch

import numpy as np

from till import GRADE, STRIPS, inset, low_ground, returning, stubble, work


class Cultivation(TestCase):
    def test_real_clearance(self):
        field = np.ones((37, 51), bool)
        field[6, 7] = False
        field[26:30, 31] = False
        y, x = np.indices(field.shape)
        expected = np.minimum.reduce([np.hypot(y - j, x - i) for j, i in zip(*np.where(~field), strict=True)])
        distance, _ = inset(field)
        np.testing.assert_allclose(distance, np.maximum(0.0, expected - 0.5) / 4, atol=1.0e-6)

    def test_pairs_follow_the_arc(self):
        radius = 5.5
        angle = np.linspace(0.0, np.pi / 2, 60)
        for offset, ink in ((-0.91, 1.0), (0.0, 0.0), (0.91, 1.0)):
            across = radius - (radius + offset) * np.cos(angle)
            inset_m = 4.12 + radius - (radius + offset) * np.sin(angle)
            for v in (across, 19.0 - across):
                np.testing.assert_allclose(returning(v, 19.0, inset_m, radius, lambda _: 9.0), ink)

        # No room in the neighbouring run. Keep the centre of the field,
        # but lose the outside turn at the corner.
        def narrow(m):
            return np.where(m > 10.0, 0.0, 8.0)

        self.assertEqual(returning(0.91, 19.0, 13.0, radius, narrow), 1.0)
        self.assertEqual(returning(5.5, 19.0, 5.03, radius, narrow), 0.0)

    def test_drainage(self):
        y, x = np.indices((41, 41))
        z = 2 * x - 0.5 * y
        np.testing.assert_equal(low_ground(z, x / 2, y / 2), np.zeros_like(z))
        z[21, 21] -= 0.4
        self.assertEqual(low_ground(z, 10.5, 10.5), 1.0)

    def test_protected_edges_and_crops(self):
        shape = (168, 185)
        mask = np.ones(shape, bool)
        mask[:, :8] = False
        mask[11:21, :] = False
        marks = np.zeros((*shape, 3), "uint8")
        marks[:25, :, 0] = 178
        marks[25:72, 62:110, 1] = 1
        marks[93:123, :, 2] = 1
        z = np.zeros((2049, 2049), "f")
        forbidden = ~mask | marks.any(axis=2)
        results = []
        for kind in (1, 2, 3, 4, 1):
            maps = [np.full_like(marks, 91) for _ in range(2)]
            work(mask, marks, z, 12, 0.71, kind, maps, None)
            for data in maps:
                self.assertTrue((data[forbidden] == 91).all())
                self.assertTrue((data[~forbidden] != 91).any())
            results.append(maps[0].tobytes())
        self.assertEqual(len(set(results)), 4)
        self.assertEqual(results[0], results[-1])

    def test_litter_respects_road_and_soil(self):
        mask = np.ones((126, 150), bool)
        mask[:, :9] = False
        mask[66:72] = False
        empty = np.zeros_like(mask, dtype="uint8")
        origin = (325, 751)
        placement = stubble(mask, empty, 0.48, origin)
        self.assertEqual(placement, stubble(mask, empty, 0.48, origin))
        self.assertFalse(stubble(mask, empty + 255, 0.48, origin))
        self.assertEqual(set(range(8)), {r[0] for r in placement})
        for key, x, y, yaw, width, height in placement:
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
            j, i = int((y - origin[1]) * 4), int((x - origin[0]) * 4)
            self.assertTrue(mask[max(0, j - 3) : j + 4, max(0, i - 3) : i + 4].all())

    def test_release(self):
        pins = json.loads(Path(__file__).with_name("till_release.json").read_bytes())
        prior = json.loads(Path(__file__).with_name("furrow_release.json").read_bytes())
        self.assertEqual(pins["grade"], GRADE)
        self.assertEqual(pins["litter"]["file"], "stubble.json")
        self.assertGreater(pins["litter"]["count"], 0)
        self.assertRegex(pins["litter"]["sha256"], "^[0-9a-f]{64}$")
        self.assertEqual(tuple(pins["strips"]), STRIPS)
        for name in ("map_sha256", "edge_sha256", "channels", "pixels_per_m", "origin"):
            self.assertEqual(pins["ground"][name], prior[name])
        for key in ("albedo", "substrate", "detail"):
            rec = pins["detail"] if key == "detail" else pins["ground"][key]
            self.assertRegex(rec["sha256"], "^[0-9a-f]{64}$")
            self.assertEqual(rec["file"], f"{key}-{rec['sha256'][:16]}.png")

    def test_import_does_not_claim_existing_packages(self):
        ue, imp = MagicMock(), MagicMock()
        imp.FOLDER = "/Game/Environment/Vale"
        mods = {
            "unreal": ue,
            "import_vale_ground": imp,
            "brew": MagicMock(),
            "alder_study": MagicMock(Study=object),
            "pannier_study": MagicMock(),
        }
        with patch.dict("sys.modules", mods):
            study = runpy.run_path(str(Path(__file__).with_name("till_study.py")))
        assets = ue.EditorAssetLibrary
        files = {"albedo": (None, "A"), "substrate": (None, "B")}
        with TemporaryDirectory() as tmp:
            trace = Path(tmp) / "Trample"
            trace.mkdir()
            for name in ("poses.txt", "mask.rgba", "Tread.png", "sward.json"):
                (trace / name).write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "Unexpected Trample input"):
                study["drive_folder"](Path(tmp), True)

            ue.Paths.convert_relative_path_to_full.return_value = tmp
            assets.does_asset_exist.side_effect = [False, True]
            with self.assertRaises(FileExistsError):
                study["load_maps"](files)
            imp.import_texture.assert_not_called()
            assets.delete_asset.assert_not_called()
            assets.does_asset_exist.side_effect = [False, False, True, True]
            imp.import_texture.side_effect = [
                MagicMock(get_editor_property=lambda _: True),
                ValueError("partial"),
            ]
            with self.assertRaisesRegex(ValueError, "partial"):
                study["load_maps"](files)
            self.assertEqual(
                [c.args[0] for c in assets.delete_asset.call_args_list],
                [imp.FOLDER + "/B", imp.FOLDER + "/A"],
            )
