import pathlib
import tempfile
import unittest

from check_simcore_wrappers import problems


class WrapperCheck(unittest.TestCase):
    def make(self, sources, wrappers):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "src").mkdir()
        (d / "w").mkdir()
        for s in sources:
            (d / "src" / f"{s}.cpp").write_text("")
        for w, inc in wrappers.items():
            (d / "w" / f"SimCore_{w}.cpp").write_text(f'#include "../../../../simcore/src/{inc}.cpp"\n')
        return d / "src", d / "w"

    def test_in_sync(self):
        self.assertEqual(problems(*self.make(["a", "b"], {"a": "a", "b": "b"})), [])

    def test_missing_wrapper(self):
        self.assertIn("missing wrapper", problems(*self.make(["a", "b"], {"a": "a"}))[0])

    def test_orphan_wrapper(self):
        self.assertIn("wrapper without source", problems(*self.make(["a"], {"a": "a", "z": "z"}))[0])

    def test_wrong_include(self):
        self.assertIn("does not include", problems(*self.make(["a"], {"a": "b"}))[0])

    def test_commented_include(self):
        src, w = self.make(["a"], {"a": "a"})
        (w / "SimCore_a.cpp").write_text('// #include "../../../../simcore/src/a.cpp"\n')
        self.assertIn("does not include", problems(src, w)[0])

    def test_real_repo(self):
        self.assertEqual(problems(), [])


if __name__ == "__main__":
    unittest.main()
