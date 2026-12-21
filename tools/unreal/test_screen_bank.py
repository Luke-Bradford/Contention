"""Tests for screen_bank.py (#1249): the kit is checked against Codex's pins before anything is imported, and the asset paths are
the ones the C++ loads. No engine.

  python -m unittest discover -s tools/unreal -p test_screen_bank.py -v
"""
import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import screen_bank  # noqa: E402


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Kit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.kit = Path(self.tmp.name) / "Bank916Kit"
        (self.kit / "Textures").mkdir(parents=True)
        self.files = {f"screen_smoke{s}.png": f"sheet{s}".encode() for s in ("", "_rlt", "_bbf")}
        for name, data in self.files.items():
            (self.kit / "Textures" / name).write_bytes(data)
        row = dict(screen_bank.LAYOUT, name="screen_smoke", loop=True, texture="screen_smoke.png",
                   data_linear=["screen_smoke_rlt.png", "screen_smoke_bbf.png"])
        self.meta = {"effects": [row], "sha256": {k: digest(v) for k, v in self.files.items()}}
        self.write(self.meta)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, meta, release=None):
        (self.kit / "screen.json").write_text(json.dumps(meta))
        self.release = Path(self.tmp.name) / "bank_release.json"
        self.release.write_text(json.dumps(meta if release is None else release))

    def test_good_kit_gives_three_sheets_in_material_order(self):
        sheets = screen_bank.check_kit(self.kit, self.release)
        self.assertEqual([p.name for p, *_ in sheets], ["screen_smoke.png", "screen_smoke_rlt.png", "screen_smoke_bbf.png"])
        self.assertEqual([a for _, a, _, _ in sheets], ["T_FxScreen_smoke", "T_FxScreen_smoke_RLT", "T_FxScreen_smoke_BBF"])
        self.assertEqual([lin for _, _, lin, _ in sheets], [False, True, True])   # the atlas sRGB, the light maps linear
        self.assertEqual([d for *_, d in sheets], [digest(v) for v in self.files.values()])

    def test_record_not_the_release_is_refused(self):
        other = copy.deepcopy(self.meta)
        other["effects"][0]["duration_s"] = 6.0
        self.write(self.meta, release=other)
        with self.assertRaisesRegex(ValueError, "not the pinned release"):
            screen_bank.check_kit(self.kit, self.release)

    def test_sheet_not_its_pin_is_refused(self):
        (self.kit / "Textures" / "screen_smoke_bbf.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "screen_smoke_bbf.png: sha256"):
            screen_bank.check_kit(self.kit, self.release)

    def test_missing_sheet_or_record_is_refused(self):
        (self.kit / "Textures" / "screen_smoke_rlt.png").unlink()
        with self.assertRaisesRegex(ValueError, "screen_smoke_rlt.png not found"):
            screen_bank.check_kit(self.kit, self.release)
        (self.kit / "screen.json").unlink()
        with self.assertRaisesRegex(ValueError, "screen.json not found"):
            screen_bank.check_kit(self.kit, self.release)

    def test_malformed_record_is_a_value_error(self):
        (self.kit / "screen.json").write_text("{not json")
        with self.assertRaisesRegex(ValueError, "not JSON"):
            screen_bank.check_kit(self.kit, self.release)

    def test_missing_pin_is_refused(self):
        meta = copy.deepcopy(self.meta)
        del meta["sha256"]["screen_smoke_rlt.png"]
        self.write(meta)
        with self.assertRaisesRegex(ValueError, "no sha256 pin for screen_smoke_rlt.png"):
            screen_bank.check_kit(self.kit, self.release)
        del meta["sha256"]
        self.write(meta)
        with self.assertRaisesRegex(ValueError, "no sha256 pin for screen_smoke.png"):
            screen_bank.check_kit(self.kit, self.release)

    def test_layout_the_cpp_does_not_play_is_refused(self):
        for key, value in (("frames", 48), ("grid", [6, 8]), ("pivot_uv", [0.5, 0.95]), ("duration_s", 4.0)):
            meta = copy.deepcopy(self.meta)
            meta["effects"][0][key] = value
            self.write(meta)
            with self.assertRaisesRegex(ValueError, f"layout.*{key}"):
                screen_bank.check_kit(self.kit, self.release)

    def test_sheet_order_is_checked(self):
        meta = copy.deepcopy(self.meta)
        meta["effects"][0]["data_linear"] = ["screen_smoke_bbf.png", "screen_smoke_rlt.png"]
        self.write(meta)
        with self.assertRaisesRegex(ValueError, "sheets"):
            screen_bank.check_kit(self.kit, self.release)


class Contract(unittest.TestCase):
    def test_cpp_loads_the_imported_assets_in_material_order(self):
        text = screen_bank.VFX_H.read_text(encoding="utf-8")
        self.assertEqual(screen_bank.cpp_paths(text), [screen_bank.object_path(a) for a in screen_bank.ASSETS])
        params = text[text.index("ScreenBankParams[]"):].split(";", 1)[0]
        self.assertEqual([p for _, p, _ in screen_bank.SHEETS], [s.split('"')[0] for s in params.split('TEXT("')[1:]])

    def test_never_the_shared_library_or_codex_bench(self):
        self.assertFalse(screen_bank.FOLDER.startswith(("/Game/Fx/", "/Game/Bench")))
        self.assertNotEqual(screen_bank.FOLDER.split("/")[2], "Fx")

    def test_layout_is_the_grey_clips(self):
        # The C++ plays the bank at the grey clip's length (EBook::GreySmoke, 5 s) and foot (FlipFootDrop = pivot v - 0.5).
        text = screen_bank.VFX_CPP.read_text(encoding="utf-8")
        self.assertIn('{TEXT("/Game/Fx/M_FxFlip_building_smoke.M_FxFlip_building_smoke"), 5.0f, 1}', text)
        self.assertIn("constexpr float FlipFootDrop = 0.4609375f;", text)
        self.assertEqual(screen_bank.LAYOUT["pivot_uv"][1] - 0.5, 0.4609375)

    def test_pinned_release_layout_matches(self):
        # The real release Codex pinned (tools/art/court/bank_release.json) passes the layout and sheet checks.
        release = json.loads(screen_bank.RELEASE.read_bytes())
        (row,) = [r for r in release["effects"] if r["name"] == screen_bank.CLIP]
        for key, value in screen_bank.LAYOUT.items():
            self.assertEqual(row[key], value, key)
        self.assertEqual(sorted(release["sha256"]), sorted(f"screen_smoke{s}.png" for s, _, _ in screen_bank.SHEETS))


if __name__ == "__main__":
    unittest.main()
