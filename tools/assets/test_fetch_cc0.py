import io
import pathlib
import tempfile
import unittest
import zipfile
from unittest import mock

import fetch_cc0


def zip_with(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data, attr in entries:
            info = zipfile.ZipInfo(name)
            if attr:
                info.external_attr = attr
            z.writestr(info, data)
    buf.seek(0)
    return zipfile.ZipFile(buf)


class SafeExtract(unittest.TestCase):
    def dest(self):
        return pathlib.Path(tempfile.mkdtemp())

    def test_normal(self):
        d = self.dest()
        fetch_cc0.safe_extract(zip_with([("a/b.jpg", b"x", 0)]), d)
        self.assertTrue((d / "a" / "b.jpg").exists())

    def test_escape(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.safe_extract(zip_with([("../evil.txt", b"x", 0)]), self.dest())

    def test_symlink(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.safe_extract(zip_with([("link", b"/etc/passwd", (0o120777 << 16))]), self.dest())

    def test_size_cap(self):
        with mock.patch.object(fetch_cc0, "MAX_UNPACKED_BYTES", 10):
            with self.assertRaises(RuntimeError):
                fetch_cc0.safe_extract(zip_with([("big.bin", b"x" * 100, 0)]), self.dest())


class Pick(unittest.TestCase):
    def test_malformed_api_output_is_skipped(self):
        found = {"foundAssets": [
            "junk", {"assetId": "../x"}, {"assetId": "Ok001"},
            {"assetId": "Good002", "downloadFolders": {"default": {"downloadFiletypeCategories": {"zip": {
                "downloads": [{"attribute": "2K-JPG", "fullDownloadPath": "https://ambientcg.com/get?file=G.zip",
                               "size": 5}]}}}}},
        ]}
        with mock.patch.object(fetch_cc0, "get_json", return_value=found):
            got = fetch_cc0.pick("x", 5, set())
        self.assertEqual([g["id"] for g in got], ["Good002"])

    def test_refuses_foreign_host(self):
        with self.assertRaises(RuntimeError):
            fetch_cc0.get_bytes("https://example.com/x.zip")


if __name__ == "__main__":
    unittest.main()
