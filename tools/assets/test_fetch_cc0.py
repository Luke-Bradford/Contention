import io
import pathlib
import tempfile
import unittest
import urllib.error
import zipfile
from unittest import mock

import fetch_cc0


def zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data, attr in entries:
            info = zipfile.ZipInfo(name)
            if attr:
                info.external_attr = attr
            z.writestr(info, data)
    return buf.getvalue()


def zip_with(entries):
    return zipfile.ZipFile(io.BytesIO(zip_bytes(entries)))


def tmpdir():
    return pathlib.Path(tempfile.mkdtemp())


class FakeResponse(io.BytesIO):
    def __init__(self, data, final_url):
        super().__init__(data)
        self.final_url = final_url

    def geturl(self):
        return self.final_url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SafeExtract(unittest.TestCase):
    def test_normal(self):
        d = tmpdir()
        fetch_cc0.safe_extract(zip_with([("a/b.jpg", b"x", 0)]), d)
        self.assertTrue((d / "a" / "b.jpg").exists())

    def test_escape(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.safe_extract(zip_with([("../evil.txt", b"x", 0)]), tmpdir())

    def test_symlink(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.safe_extract(zip_with([("link", b"/etc/passwd", (0o120777 << 16))]), tmpdir())

    def test_size_cap_counts_written_bytes(self):
        with mock.patch.object(fetch_cc0, "MAX_UNPACKED_BYTES", 10):
            with self.assertRaises(RuntimeError):
                fetch_cc0.safe_extract(zip_with([("big.bin", b"x" * 100, 0)]), tmpdir())


class Install(unittest.TestCase):
    def test_success_renames_into_place(self):
        d = tmpdir() / "Mat001"
        fetch_cc0.install(zip_bytes([("t.jpg", b"x", 0)]), d)
        self.assertTrue((d / "t.jpg").exists())
        self.assertFalse(d.with_name("Mat001.partial").exists())

    def test_failure_leaves_nothing_a_rerun_would_trust(self):
        d = tmpdir() / "Mat002"
        with self.assertRaises(RuntimeError):
            fetch_cc0.install(zip_bytes([("ok.jpg", b"x", 0), ("../evil", b"x", 0)]), d)
        self.assertFalse(d.exists())
        self.assertFalse(d.with_name("Mat002.partial").exists())


class Manifest(unittest.TestCase):
    def test_round_trip_and_corrupt(self):
        p = tmpdir() / "manifest.json"
        fetch_cc0.save_manifest(p, {"A": {"licence": "CC0-1.0"}})
        self.assertEqual(fetch_cc0.load_manifest(p)["A"]["licence"], "CC0-1.0")
        p.write_text("{not json", encoding="utf-8")
        self.assertEqual(fetch_cc0.load_manifest(p), {})


class Fetch(unittest.TestCase):
    def test_refuses_foreign_host(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.get_bytes("https://example.com/x.zip")

    def test_refuses_redirect_off_host(self):
        resp = FakeResponse(b"zip", "https://evil.example/x.zip")
        with mock.patch("urllib.request.urlopen", return_value=resp):
            with self.assertRaises(RuntimeError):
                fetch_cc0.get_bytes("https://ambientcg.com/get?file=x.zip")

    def test_response_cap(self):
        resp = FakeResponse(b"x" * 50, "https://ambientcg.com/get?file=x.zip")
        with mock.patch("urllib.request.urlopen", return_value=resp), \
                mock.patch.object(fetch_cc0, "MAX_ZIP_BYTES", 10):
            with self.assertRaises(RuntimeError):
                fetch_cc0.get_bytes("https://ambientcg.com/get?file=x.zip")

    def test_4xx_not_retried(self):
        err = urllib.error.HTTPError("https://ambientcg.com/x", 404, "nf", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=err) as m, mock.patch("time.sleep"):
            with self.assertRaises(RuntimeError):
                fetch_cc0.get_bytes("https://ambientcg.com/x")
        self.assertEqual(m.call_count, 1)


class Pick(unittest.TestCase):
    def test_malformed_api_output_is_skipped(self):
        found = {"foundAssets": [
            "junk", {"assetId": "../x"}, {"assetId": "Ok001"},          # bad id; missing downloadFolders
            {"assetId": "Bad003", "downloadFolders": "nope"},              # wrong type
            {"assetId": "Size004", "downloadFolders": {"default": {"downloadFiletypeCategories": {"zip": {
                "downloads": [{"attribute": "2K-JPG", "fullDownloadPath": "https://ambientcg.com/get?file=S.zip",
                               "size": "abc"}]}}}}},                       # malformed size -> 0
            {"assetId": "Good002", "downloadFolders": {"default": {"downloadFiletypeCategories": {"zip": {
                "downloads": [{"attribute": "2K-JPG", "fullDownloadPath": "https://ambientcg.com/get?file=G.zip",
                               "size": 5}]}}}}},
            {"assetId": "Evil005", "downloadFolders": {"default": {"downloadFiletypeCategories": {"zip": {
                "downloads": [{"attribute": "2K-JPG", "fullDownloadPath": "https://evil.example/E.zip"}]}}}}},
        ]}
        with mock.patch.object(fetch_cc0, "get_json", return_value=found):
            got = fetch_cc0.pick("x", 9, set())
        self.assertEqual([(g["id"], g["size"]) for g in got], [("Size004", 0), ("Good002", 5)])

    def test_as_size_inf_nan(self):
        self.assertEqual(fetch_cc0.as_size(float("inf")), 0)
        self.assertEqual(fetch_cc0.as_size(float("nan")), 0)

    def test_non_json_response_is_empty(self):
        resp = FakeResponse(b"<html>down</html>", "https://ambientcg.com/api/v2/full_json")
        with mock.patch("urllib.request.urlopen", return_value=resp):
            self.assertEqual(fetch_cc0.get_json("https://ambientcg.com/api/v2/full_json"), {})


class Robustness(unittest.TestCase):
    def test_file_dir_collision_raises_oserror(self):
        # main() skips an asset on OSError; this checks the collision surfaces as one and leaves nothing behind.
        d = tmpdir() / "Mat003"
        with self.assertRaises(OSError):
            fetch_cc0.install(zip_bytes([("a", b"x", 0), ("a/b.jpg", b"x", 0)]), d)
        self.assertFalse(d.exists())

    def test_empty_folder_is_not_installed(self):
        d = tmpdir() / "Mat004"
        d.mkdir()
        self.assertFalse(fetch_cc0.is_installed(d))
        (d / "t.jpg").write_bytes(b"x")
        self.assertTrue(fetch_cc0.is_installed(d))

    def test_main_skips_failed_asset_and_continues(self):
        out = tmpdir()
        plan = [{"id": "Bad001", "term": "t", "url": "https://ambientcg.com/a", "size": 1, "tags": []},
                {"id": "Good001", "term": "t", "url": "https://ambientcg.com/b", "size": 1, "tags": []}]
        data = {"https://ambientcg.com/a": b"not a zip", "https://ambientcg.com/b": zip_bytes([("t.jpg", b"x", 0)])}
        with mock.patch.object(fetch_cc0, "pick", side_effect=[plan] + [[]] * 99), \
                mock.patch.object(fetch_cc0, "get_bytes", side_effect=lambda u: data[u]), \
                mock.patch("sys.argv", ["fetch_cc0", "--out", str(out)]):
            self.assertEqual(fetch_cc0.main(), 1)
        self.assertTrue((out / "Good001" / "t.jpg").exists())
        self.assertFalse((out / "Bad001").exists())
        self.assertEqual(sorted(fetch_cc0.load_manifest(out / "manifest.json")), ["Good001"])

    def test_failed_search_skipped_and_stale_entry_dropped(self):
        out = tmpdir()
        fetch_cc0.save_manifest(out / "manifest.json", {"Bad001": {"licence": "CC0-1.0"}})  # from an earlier run
        plan = [{"id": "Bad001", "term": "t", "url": "https://ambientcg.com/a", "size": 1, "tags": []}]
        searches = [RuntimeError("HTTP 404"), plan] + [[]] * 99
        with mock.patch.object(fetch_cc0, "pick", side_effect=searches), \
                mock.patch.object(fetch_cc0, "get_bytes", return_value=b"not a zip"), \
                mock.patch("sys.argv", ["fetch_cc0", "--out", str(out)]):
            self.assertEqual(fetch_cc0.main(), 1)
        self.assertEqual(fetch_cc0.load_manifest(out / "manifest.json"), {})

    def test_as_size_bool(self):
        self.assertEqual(fetch_cc0.as_size(True), 0)


if __name__ == "__main__":
    unittest.main()
