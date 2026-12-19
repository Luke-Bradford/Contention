"""Tests for import_vale_moisture's checks (#1188). Stdlib only: Pillow is imported only by main()."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_vale_moisture as vm  # noqa: E402

MAP = b'{"id": "brodek_vale"}\r\n{"x": 1}\r\n'
SUB = b"substrate bytes"


def info(**over):
    d = {
        "map_sha256": hashlib.sha256(MAP.replace(b"\r\n", b"\n")).hexdigest(),
        "pixels_per_m": 4,
        "origin": "southwest",
        "channels": ["roughness", "soil", "moisture"],
        "substrate": {"file": "substrate-abc.png", "sha256": hashlib.sha256(SUB).hexdigest()},
    }
    d.update(over)
    return d


class CheckGround(unittest.TestCase):
    def test_accepts_matching_files(self):
        self.assertEqual(vm.check_ground(info(), SUB, MAP), "substrate-abc.png")

    def test_accepts_crlf_and_lf_maps(self):
        lf = MAP.replace(b"\r\n", b"\n")
        self.assertEqual(vm.check_ground(info(), SUB, lf), "substrate-abc.png")
        crlf_hash = hashlib.sha256(MAP).hexdigest()
        self.assertEqual(vm.check_ground(info(map_sha256=crlf_hash), SUB, lf), "substrate-abc.png")

    def test_refuses_changed_substrate(self):
        with self.assertRaisesRegex(ValueError, "sha256"):
            vm.check_ground(info(), SUB + b"!", MAP)

    def test_refuses_another_map(self):
        with self.assertRaisesRegex(ValueError, "map_sha256"):
            vm.check_ground(info(), SUB, b'{"id": "greybox_01"}\n')

    def test_refuses_other_layouts(self):
        for over in ({"channels": ["roughness", "moisture", "soil"]}, {"origin": "northwest"}, {"pixels_per_m": 2}):
            with self.subTest(over=over), self.assertRaisesRegex(ValueError, "layout"):
                vm.check_ground(info(**over), SUB, MAP)

    def test_refuses_a_path_for_the_file(self):
        for name in ("../substrate.png", "sub/substrate.png", "", None):
            bad = info(substrate={"file": name, "sha256": hashlib.sha256(SUB).hexdigest()})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "file name"):
                vm.check_ground(bad, SUB, MAP)


class CheckGrid(unittest.TestCase):
    def test_exact_size(self):
        self.assertEqual(vm.check_grid(bytes(16), 4), bytes(16))
        for n in (15, 17, 0):
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, "bytes"):
                vm.check_grid(bytes(n), 4)


class WriteAtomic(unittest.TestCase):
    def test_writes_and_leaves_no_temp(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "Vale" / "moisture.bin"
            vm.write_atomic(out, b"\x01\x02")
            self.assertEqual(out.read_bytes(), b"\x01\x02")
            self.assertFalse(out.with_suffix(".tmp").exists())


if __name__ == "__main__":
    unittest.main()
