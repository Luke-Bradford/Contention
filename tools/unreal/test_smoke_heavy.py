"""Tests for setup_smoke_heavy.py (#1163): the asset and file it swaps are build_vfx.py's, and each source is checked against its pin
before anything changes. No engine: `unreal` is a stub module here.

  python -m unittest discover -s tools/unreal -v
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    """setup_smoke_heavy imports unreal (nothing here calls it): a stub only while it loads, so other test modules that look for
    the real one still find none."""
    added = "unreal" not in sys.modules
    if added:
        sys.modules["unreal"] = types.ModuleType("unreal")
    try:
        spec = importlib.util.spec_from_file_location("setup_smoke_heavy", os.path.join(HERE, "setup_smoke_heavy.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if added:
            del sys.modules["unreal"]
    return module


SETUP = load()


def digest(data):
    return hashlib.sha256(data).hexdigest()


class SmokeHeavySource(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.court = Path(self.tmp.name) / "Court"
        (self.court / "Billow904").mkdir(parents=True)
        (self.court / "Combat" / "Import" / "Textures").mkdir(parents=True)
        self.billow = b"billow smoke"
        self.combat = b"combat smoke"
        (self.court / "Billow904" / SETUP.FILE).write_bytes(self.billow)
        (self.court / "Combat" / "Import" / "Textures" / SETUP.FILE).write_bytes(self.combat)
        index = json.dumps({"textures": {SETUP.FILE: digest(self.combat)}}).encode()
        (self.court / "Combat" / "Import" / "combat.json").write_bytes(index)
        self.release = Path(self.tmp.name) / "billow_release.json"
        self.release.write_text(json.dumps({"combat": digest(index), "sha256": {SETUP.FILE: digest(self.billow)}}))
        self.saved = SETUP.RELEASE
        SETUP.RELEASE = str(self.release)

    def tearDown(self):
        SETUP.RELEASE = self.saved
        self.tmp.cleanup()

    def test_each_choice_is_its_pinned_file(self):
        path, got = SETUP.source("billow", self.court)
        self.assertEqual(path, self.court / "Billow904" / SETUP.FILE)
        self.assertEqual(got, digest(self.billow))
        path, got = SETUP.source("combat", self.court)
        self.assertEqual(path, self.court / "Combat" / "Import" / "Textures" / SETUP.FILE)
        self.assertEqual(got, digest(self.combat))

    def test_a_changed_image_is_refused(self):
        (self.court / "Billow904" / SETUP.FILE).write_bytes(b"something else")
        with self.assertRaises(SystemExit):
            SETUP.source("billow", self.court)
        (self.court / "Combat" / "Import" / "Textures" / SETUP.FILE).write_bytes(b"something else")
        with self.assertRaises(SystemExit):
            SETUP.source("combat", self.court)

    def test_a_changed_combat_index_is_refused(self):
        (self.court / "Combat" / "Import" / "combat.json").write_text(json.dumps({"textures": {SETUP.FILE: "0" * 64}}))
        with self.assertRaises(SystemExit):
            SETUP.source("combat", self.court)

    def test_a_missing_image_is_refused(self):
        (self.court / "Billow904" / SETUP.FILE).unlink()
        with self.assertRaises(SystemExit):
            SETUP.source("billow", self.court)


class SmokeHeavyAsset(unittest.TestCase):
    def test_asset_and_file_are_build_vfx_s(self):
        with open(os.path.join(HERE, "build_vfx.py"), encoding="utf-8") as fh:
            text = fh.read()
        root = re.search(r'^ROOT = "([^"]+)"', text, re.M).group(1)
        entry = re.search(r'"T_FxSmokeHeavy": \("([^"]+)", (True|False)\)', text)
        self.assertIsNotNone(entry)
        self.assertEqual(SETUP.ASSET, f"{root}/Textures/T_FxSmokeHeavy")
        self.assertEqual(SETUP.FILE, entry.group(1))
        self.assertEqual(entry.group(2), "True")  # sRGB: the reimport keeps it (SETTINGS)
        self.assertIn("srgb", SETUP.SETTINGS)

    def test_the_pin_file_names_the_image(self):
        with open(SETUP.RELEASE, encoding="utf-8") as fh:
            pins = json.load(fh)
        self.assertIn(SETUP.FILE, pins["sha256"])
        self.assertRegex(pins["combat"], r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
