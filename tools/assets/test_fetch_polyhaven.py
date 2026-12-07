import hashlib
import pathlib
import tempfile
import unittest
from unittest import mock

import fetch_polyhaven as ph

URL = "https://dl.polyhaven.org/file/ph-assets/Models/x"


def md5(b):
    return hashlib.md5(b).hexdigest()


def tmpdir():
    return pathlib.Path(tempfile.mkdtemp())


class SafeRel(unittest.TestCase):
    def test_accepts_plain_relative(self):
        self.assertEqual(ph.safe_rel("textures/a_2k.jpg"), "textures/a_2k.jpg")

    def test_rejects_escapes(self):
        for bad in ("../x", "/etc/passwd", "a/../../x", "C:/x", "a\\b", "", "a//b", "./a", None, 3):
            with self.assertRaises(RuntimeError, msg=repr(bad)):
                ph.safe_rel(bad)


class Plan(unittest.TestCase):
    def test_model_plan(self):
        files = {"gltf": {"2k": {"gltf": {"url": URL + ".gltf", "md5": "a" * 32, "size": 10, "include": {
            "textures/t.jpg": {"url": URL + ".jpg", "md5": "b" * 32, "size": 5}}}}}}
        es = ph.plan_model("Crate", files)
        self.assertEqual([e["rel"] for e in es], ["Crate.gltf", "textures/t.jpg"])

    def test_model_plan_rejects_foreign_host_and_bad_paths(self):
        bad_host = {"gltf": {"2k": {"gltf": {"url": "https://evil.example/x", "md5": "a" * 32}}}}
        bad_path = {"gltf": {"2k": {"gltf": {"url": URL, "md5": "a" * 32, "include": {
            "../evil": {"url": URL, "md5": "b" * 32}}}}}}
        for files in (bad_host, bad_path, {}, {"gltf": "nope"}):
            with self.assertRaises(RuntimeError):
                ph.plan_model("X", files)

    def test_hdri_plan(self):
        files = {"hdri": {"2k": {"hdr": {"url": "https://dl.polyhaven.org/h.hdr", "md5": "c" * 32}}}}
        self.assertEqual(ph.plan_hdri("sky", files)[0]["rel"], "sky_2k.hdr")


class Install(unittest.TestCase):
    def test_verified_install(self):
        dest = tmpdir() / "Crate"
        es = [{"rel": "Crate.gltf", "url": URL, "md5": md5(b"g")},
              {"rel": "textures/t.jpg", "url": URL + "2", "md5": md5(b"t")}]
        data = {URL: b"g", URL + "2": b"t"}
        ph.install(es, dest, get=data.__getitem__)
        self.assertEqual((dest / "textures" / "t.jpg").read_bytes(), b"t")
        self.assertFalse(dest.with_name("Crate.partial").exists())

    def test_checksum_mismatch_leaves_nothing(self):
        dest = tmpdir() / "Crate"
        es = [{"rel": "a", "url": URL, "md5": md5(b"g")}, {"rel": "b", "url": URL, "md5": "0" * 32}]
        with self.assertRaises(RuntimeError):
            ph.install(es, dest, get=lambda u: b"g")
        self.assertFalse(dest.exists())
        self.assertFalse(dest.with_name("Crate.partial").exists())

    def test_asset_size_cap(self):
        dest = tmpdir() / "Big"
        es = [{"rel": "a", "url": URL, "md5": md5(b"x" * 20)}]
        with mock.patch.object(ph, "MAX_ASSET_BYTES", 10), self.assertRaises(RuntimeError):
            ph.install(es, dest, get=lambda u: b"x" * 20)
        self.assertFalse(dest.exists())


class Fetch(unittest.TestCase):
    def test_refuses_foreign_host(self):
        with self.assertRaises(RuntimeError):
            ph.fetch("https://example.com/x", 10)


class Main(unittest.TestCase):
    def test_bad_asset_skipped_others_installed(self):
        out = tmpdir()
        good = {"gltf": {"2k": {"gltf": {"url": URL, "md5": md5(b"g")}}}}
        with mock.patch.object(ph, "MODELS", ["Good", "Gone"]), \
                mock.patch.object(ph, "pick_hdris", return_value=[]), \
                mock.patch.object(ph, "get_json", side_effect=lambda u: good if u.endswith("/Good") else {}), \
                mock.patch.object(ph, "fetch", return_value=b"g"), \
                mock.patch("sys.argv", ["fetch_polyhaven", "--out", str(out)]):
            self.assertEqual(ph.main(), 1)
        self.assertTrue((out / "models" / "Good" / "Good.gltf").exists())
        manifest = ph.load_manifest(out / "manifest.json")
        self.assertEqual(sorted(manifest), ["Good"])
        self.assertEqual(manifest["Good"]["licence"], "CC0-1.0")


if __name__ == "__main__":
    unittest.main()
