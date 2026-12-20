"""#1235: the Vale ground binds Codex's track pass as he ships it, and the game sets the parameters that pass reads. Stdlib only."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMPORT = ROOT / "tools/unreal/import_vale_ground.py"
TREAD = ROOT / "tools/art/court/tread_material.py"
MAP_VIEW = ROOT / "Source/Contention/Private/ContentionMapViewTread.cpp"
LAYER = ROOT / "Source/Contention/Public/ContentionTread.h"


class TreadPass(unittest.TestCase):
    def test_import_connects_codex_pass_before_the_recompile(self):
        text = IMPORT.read_text(encoding="utf-8")
        body = text[text.index("def build_material("):text.index("def run(")]
        connect = body.index("tread_pass().connect(mat, traffic_tex)")
        self.assertLess(connect, body.index("mel.recompile_material(mat)"), "TREAD.md 4: once, before recompiling")
        self.assertGreater(connect, body.index("unreal.MaterialProperty.MP_SPECULAR"), "on the finished ground graph")
        self.assertIn('REPO / "tools" / "art" / "court" / "tread_material.py"', text)
        # Loaded inside a function from its own folder (not on this script's path), never at import time.
        self.assertNotRegex(text, r"(?m)^import tread_material|^from tread_material")

    def test_codex_parameter_names_are_the_ones_the_game_sets(self):
        codex = TREAD.read_text(encoding="utf-8")
        self.assertIn('def connect(mat, default_tex, *, prefix="Tread"', codex)
        for suffix in ("Area", "Amount", "Mask"):
            self.assertIn(f'parameter_name=prefix + "{suffix}"', codex)
        game = MAP_VIEW.read_text(encoding="utf-8")
        for name in ("TreadMask", "TreadArea", "TreadAmount"):
            self.assertRegex(game, rf'FName \w+\(TEXT\("{name}"\)\)')
        # The area's square width comes from one reciprocal (Area.z) and the mask is linear: the window must be square and linear.
        self.assertIn("return (LocationCm.xy*float2(.01,-.01) - Area.xy)*Area.z;", codex)
        self.assertIn("SAMPLERTYPE_LINEAR_COLOR", codex)

    def test_neutral_default_is_the_neutral_texel(self):
        # The default mask (the traffic default, R 255 G 0 B 0 A 255) is TREAD.md's neutral texel, and the layer's.
        text = IMPORT.read_text(encoding="utf-8")
        self.assertIn("vale_ground_rules.tiny_png(4, 4, (255, 0, 0, 255))", text)
        self.assertIn("inline const FColor Neutral(255, 0, 0, 255);", LAYER.read_text(encoding="utf-8"))

    def test_window_constants(self):
        header = LAYER.read_text(encoding="utf-8")
        side = int(re.search(r"WindowTexels = (\d+);", header).group(1))
        page = int(re.search(r"PageTexels = (\d+);", header).group(1))
        mips = int(re.search(r"WindowMips = (\d+);", header).group(1))
        self.assertEqual(side % page, 0)
        self.assertGreaterEqual(side >> (mips - 1), 1)


if __name__ == "__main__":
    unittest.main()
