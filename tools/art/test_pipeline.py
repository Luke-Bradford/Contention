"""Tests for the parts of tools/art/pipeline that run without Blender (the compare sheet)."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

PIPELINE = pathlib.Path(__file__).resolve().parent / "pipeline"
sys.path.insert(0, str(PIPELINE))
import compare_sheet  # noqa: E402


class Stats(unittest.TestCase):
    def test_black_is_all_dark(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (0, 0, 0)))
        self.assertEqual((s["luminance"], s["saturation"], s["dark_share"]), (0.0, 0.0, 1.0))

    def test_grey_has_no_saturation_and_is_not_dark(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (128, 128, 128)))
        self.assertAlmostEqual(s["luminance"], 128 / 255, places=3)
        self.assertEqual((s["saturation"], s["dark_share"]), (0.0, 0.0))

    def test_pure_red_is_fully_saturated(self):
        s = compare_sheet.stats(Image.new("RGB", (40, 30), (255, 0, 0)))
        self.assertAlmostEqual(s["saturation"], 1.0, places=3)
        self.assertAlmostEqual(s["luminance"], 0.5, places=3)

    def test_half_dark_image(self):
        img = Image.new("RGB", (96, 54), (200, 200, 200))
        img.paste((0, 0, 0), (0, 0, 48, 54))
        self.assertAlmostEqual(compare_sheet.stats(img)["dark_share"], 0.5, places=2)


class Sheet(unittest.TestCase):
    def run_tool(self, tmp, crop):
        ref, shot, out = tmp / "ref.png", tmp / "shot.png", tmp / "out" / "sheet.png"
        Image.new("RGB", (200, 100), (40, 40, 40)).save(ref)
        Image.new("RGB", (320, 180), (120, 110, 100)).save(shot)
        cmd = [sys.executable, str(PIPELINE / "compare_sheet.py"), "--ref", str(ref), "--render", str(shot),
               "--out", str(out)] + (["--crop", crop] if crop else [])
        return subprocess.run(cmd, capture_output=True, text=True), out

    def test_sheet_is_reference_then_render_at_one_height(self):
        with tempfile.TemporaryDirectory() as d:
            done, out = self.run_tool(pathlib.Path(d), "0,0,100,100")
            self.assertEqual(done.returncode, 0, done.stderr)
            with Image.open(out) as sheet:
                # cropped reference is square (540 wide), the 16:9 render is 960 wide, 8 px between them
                self.assertEqual(sheet.size, (540 + 8 + 960, compare_sheet.HEIGHT + 44))

    def test_crop_outside_the_reference_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            done, out = self.run_tool(pathlib.Path(d), "0,0,400,100")
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("--crop", done.stderr)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
