"""Tests of exr_read.py and meter_cards.py (#705). Run: python -m unittest tools/unreal/test_exr_read.py"""
import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exr_read  # noqa: E402
import meter_cards  # noqa: E402


def attr(name, kind, payload):
    return name.encode() + b"\0" + kind.encode() + b"\0" + struct.pack("<I", len(payload)) + payload


def write_exr(path, channels, compression=0, ptype=1):
    """An uncompressed scanline EXR of {name: 2-D array}; channels are stored in alphabetical order, as the format wants."""
    names = sorted(channels)
    h, w = channels[names[0]].shape
    chan = b"".join(n.encode() + b"\0" + struct.pack("<IBBBBii", ptype, 0, 0, 0, 0, 1, 1) for n in names) + b"\0"
    header = (attr("channels", "chlist", chan) + attr("compression", "compression", bytes([compression]))
              + attr("dataWindow", "box2i", struct.pack("<iiii", 0, 0, w - 1, h - 1))
              + attr("displayWindow", "box2i", struct.pack("<iiii", 0, 0, w - 1, h - 1))
              + attr("lineOrder", "lineOrder", b"\0") + attr("pixelAspectRatio", "float", struct.pack("<f", 1.0))
              + attr("screenWindowCenter", "v2f", struct.pack("<ff", 0, 0)) + attr("screenWindowWidth", "float", struct.pack("<f", 1.0)) + b"\0")
    dt = "<f2" if ptype == 1 else "<f4"
    row_bytes = len(names) * w * (2 if ptype == 1 else 4)
    start = 8 + len(header) + 8 * h
    blocks = []
    for y in range(h):
        body = b"".join(channels[n][y].astype(dt).tobytes() for n in names)
        blocks.append(struct.pack("<ii", y, row_bytes) + body)
    offsets, pos = [], start
    for b in blocks:
        offsets.append(pos)
        pos += len(b)
    with open(path, "wb") as f:
        f.write(struct.pack("<II", 20000630, 2) + header + b"".join(struct.pack("<Q", o) for o in offsets) + b"".join(blocks))


class Exr(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()

    def path(self, name):
        return os.path.join(self.dir, name)

    def test_half_channels_round_trip(self):
        rng = np.random.default_rng(1)
        chans = {c: rng.random((5, 7)).astype(np.float16) for c in "RGBA"}
        write_exr(self.path("a.exr"), chans)
        got = exr_read.read_exr(self.path("a.exr"))
        self.assertEqual(sorted(got), ["A", "B", "G", "R"])
        for c in "RGBA":
            np.testing.assert_array_equal(got[c], chans[c].astype(np.float32))

    def test_float_channels(self):
        chans = {"R": np.arange(12, dtype=np.float32).reshape(3, 4) / 7.0}
        write_exr(self.path("f.exr"), chans, ptype=2)
        np.testing.assert_allclose(exr_read.read_exr(self.path("f.exr"))["R"], chans["R"])

    def test_compressed_file_is_refused(self):
        write_exr(self.path("z.exr"), {"R": np.zeros((2, 2), np.float16)}, compression=3)
        with self.assertRaisesRegex(ValueError, "compression"):
            exr_read.read_exr(self.path("z.exr"))

    def test_truncated_file_is_a_clear_error(self):
        write_exr(self.path("t.exr"), {"R": np.ones((4, 4), np.float16)})
        data = open(self.path("t.exr"), "rb").read()
        open(self.path("t.exr"), "wb").write(data[:-20])
        with self.assertRaisesRegex(ValueError, "truncated"):
            exr_read.read_exr(self.path("t.exr"))

    def test_not_exr(self):
        with open(self.path("n.exr"), "wb") as f:
            f.write(b"PNG....")
        with self.assertRaises(ValueError):
            exr_read.read_exr(self.path("n.exr"))


class Cards(unittest.TestCase):
    def frame(self, left_lum, right_lum, rendered=(40, 80)):
        """A buffer-resolution base colour with two 0.18 cards and a colour image at another size with those luminances."""
        bh, bw = rendered
        base = {c: np.full((bh, bw), 0.5, np.float32) for c in "RGB"}
        for c in "RGB":
            base[c][10:20, 5:15] = 0.18
            base[c][10:20, bw - 20:bw - 10] = 0.18
        lh, lw = bh * 2, bw * 2
        pre = {c: np.full((lh, lw), 0.4, np.float32) for c in "RGB"}
        for c in "RGB":
            pre[c][20:40, 10:30] = left_lum
            pre[c][20:40, lw - 40:lw - 20] = right_lum
        return pre, base

    def test_ratio_of_open_to_blocked(self):
        pre, base = self.frame(0.30, 0.10)
        a, b, ratio, na, nb = meter_cards.measure(pre, base)
        self.assertAlmostEqual(a, 0.30, places=3)
        self.assertAlmostEqual(b, 0.10, places=3)
        self.assertAlmostEqual(ratio, 3.0, places=2)
        self.assertEqual((na, nb), (100, 100))

    def test_no_card_found_is_an_error(self):
        pre, base = self.frame(0.3, 0.1)
        for c in "RGB":
            base[c][:] = 0.5
        with self.assertRaisesRegex(ValueError, "not found"):
            meter_cards.measure(pre, base)


if __name__ == "__main__":
    unittest.main()
