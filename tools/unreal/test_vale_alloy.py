"""#1284: the Alloy trial's rules (vale_alloy_rules), its build script and the game agree with Codex's files. Stdlib only."""
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vale_alloy_rules as rules  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HEADER = ROOT / "Source/Contention/Public/ContentionAlloy.h"
MAP_VIEW = ROOT / "Source/Contention/Private/ContentionMapViewAlloy.cpp"
BATTLE_VIEW = ROOT / "Source/Contention/Private/ContentionBattleViewAlloy.cpp"
SETUP = ROOT / "tools/unreal/setup_vale_alloy.py"
GROUND = ROOT / "tools/unreal/import_vale_ground.py"


def header_value(name):
    text = HEADER.read_text(encoding="utf-8")
    m = re.search(rf"inline constexpr (?:int32|float) {name} = ([0-9.]+)f?;", text)
    if not m:
        raise AssertionError(f"ContentionAlloy.h has no {name}")
    return float(m.group(1))


def court_module(name):
    """A plain Codex module (no unreal import) from its folder."""
    spec = importlib.util.spec_from_file_location(f"test_{name}", rules.COURT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inputs_read(code):
    """The capitalised names an HLSL body reads (its Custom node's inputs; HLSL's own words are lower case), comments left out."""
    code = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", code), flags=re.S)
    return set(re.findall(r"\b([A-Z][A-Za-z]*)\b", code))


def kit():
    """Codex's lane.bin in the main checkout's Saved/Court, when this machine has it."""
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True,
                             text=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    path = Path(out.stdout.strip()).parent / "Saved/Court/Alloy916Kit/lane.bin"
    return path if path.is_file() else None


class Lattice(unittest.TestCase):
    def test_game_lattice_is_codex(self):
        grid = rules.lattice()
        for py, cpp in (("WEST", "WestM"), ("EAST", "EastM"), ("SOUTH", "SouthM"), ("NORTH", "NorthM"), ("RATE", "Rate")):
            self.assertEqual(grid[py], header_value(cpp), f"alloy_grade.{py} vs ContentionAlloy::{cpp}")
        width, height = rules.node_counts(grid)
        self.assertEqual((width, height), (785, 385))
        self.assertEqual(width * height * rules.BYTES_PER_NODE, 1208900, "the size Codex's ALLOY.md pins")
        self.assertLessEqual(width, header_value("TextureX"))
        self.assertLessEqual(height, header_value("TextureY"))
        self.assertRegex(grid["PIN"], r"^[0-9a-f]{64}$")

    def test_reach_holds_codex_study_areas(self):
        reach = (header_value("ReachWestM"), header_value("ReachSouthM"), header_value("ReachEastM"), header_value("ReachNorthM"))
        for parameter in ("LaneArea", "RootArea"):
            x, y, inverse, _ = rules.study_area(rules.COURT / "alloy_study.py", parameter)
            side = 1.0 / inverse
            self.assertTrue(reach[0] <= x and reach[1] <= y and x + side <= reach[2] and y + side <= reach[3],
                            f"{parameter} {x, y, side} outside ContentionAlloy's reach {reach}")
        # The gun study gives the lane the same area.
        self.assertEqual(rules.study_area(rules.COURT / "gun_light.py", "LaneArea"),
                         rules.study_area(rules.COURT / "alloy_study.py", "LaneArea"))

    def test_content_file_is_the_game_one(self):
        self.assertIn(f'ContentFile = TEXT("{rules.CONTENT_FILE}")', HEADER.read_text(encoding="utf-8"))


class Profile(unittest.TestCase):
    def grid(self, raw):
        return {"WEST": 0, "EAST": 1, "SOUTH": 0, "NORTH": 1, "RATE": 2, "PIN": hashlib.sha256(raw).hexdigest()}

    def test_check_refuses_size_and_hash(self):
        raw = bytes(range(36))  # 3 x 3 nodes of 4
        rules.check_profile(raw, self.grid(raw))
        with self.assertRaisesRegex(ValueError, "expected 3 x 3"):
            rules.check_profile(raw[:-4], self.grid(raw[:-4]))
        with self.assertRaisesRegex(ValueError, "is not alloy_grade.PIN"):
            rules.check_profile(bytes(36), self.grid(raw))

    def test_bake_keeps_offsets_and_edges_and_eases_the_crown(self):
        raw = bytes([128 + 40, 10, 255, 77, 128 - 105, 0, 100, 0, 128, 255, 0, 255])
        baked = rules.bake(raw)
        self.assertEqual(len(baked), len(raw))
        self.assertEqual(baked[0::4], raw[0::4], "the offset byte as delivered: no parked belt subtracted")
        self.assertEqual(baked[1::4], raw[1::4], "apron")
        self.assertEqual(baked[3::4], raw[3::4], "lip")
        # alloy_study.refine(traffic=True): round(.78 * crown * crown / 255)
        self.assertEqual(list(baked[2::4]), [round(.78 * 255 * 255 / 255), round(.78 * 100 * 100 / 255), 0])
        self.assertEqual(list(baked[2::4]), [199, 31, 0])

    @unittest.skipUnless(kit(), "Codex's Alloy916Kit is not on this machine")
    def test_delivery_matches_the_pin(self):
        raw = kit().read_bytes()
        rules.check_profile(raw)
        offsets = raw[0::4]
        self.assertEqual(min(offsets) - 128, -105)
        self.assertEqual(max(offsets) - 128, 105)


class Shaders(unittest.TestCase):
    def test_codex_strings_are_found(self):
        for path, name in (("gun_light.py", "RUTS"), ("gun_light.py", "HEIGHT"), ("reed_study.py", "RELIEF"),
                           ("alloy_material.py", "COAT"), ("alloy_material.py", "NORMAL"), ("alloy_material.py", "ROUGH"),
                           ("gun_material.py", "WEAR")):
            self.assertTrue(rules.shader(rules.COURT / path, name).strip())

    def test_alloy_surface_inputs_are_all_wired(self):
        surface = court_module("alloy_surface")
        code = surface.surface("", surface.PARKED)
        used = inputs_read(code)
        # tread_material.connect gives Prior, Dry, TrackData, Amount and AreaUV; setup_vale_alloy.sources the scans (alloy_inputs.SCANS),
        # Field, Mask and Lane; strip_paint Strip; and Press is 0 (no parked belt).
        scans = set(court_module("alloy_inputs").SCANS.values())
        self.assertEqual(scans, {"Grass", "GrassB", "Clay", "Stones", "Mud"})
        wired = {"Prior", "Dry", "TrackData", "Amount", "AreaUV", "Field", "Mask", "Lane", "Strip", "Press"} | scans
        self.assertLessEqual(used, wired, f"inputs not wired: {sorted(used - wired)}")
        self.assertIn("Press", code, "PARKED reads the parked belt, which the trial sets to 0")

    def test_paint_strings_read_the_inputs_the_build_gives(self):
        coat = rules.shader(rules.COURT / "gun_material.py", "WEAR") + rules.shader(rules.COURT / "alloy_material.py", "COAT")
        used = inputs_read(coat)
        self.assertLessEqual(used, {"Base", "LP", "Soil", "SoilSampler", "Turret", "Failed"})
        for name in ("NORMAL", "ROUGH"):
            code = rules.shader(rules.COURT / "alloy_material.py", name)
            self.assertLessEqual(inputs_read(code), {"UV", "Norm", "Dry"})

    def test_strip_hlsl(self):
        self.assertEqual(rules.strip_uv_hlsl(), "return (LocationCm.xy*float2(.01,-.01) - Area.xy)*float2(Area.z, AreaW);")
        self.assertIn("all(UV > 0.) && all(UV < 1.)", rules.strip_mask_hlsl())

    def test_constant_reader_refuses_calls(self):
        with self.assertRaises(ValueError):
            rules.court_constants(rules.COURT / "alloy_grade.py", ("NO_SUCH_NAME",))


class Build(unittest.TestCase):
    def test_passes_in_codex_order_with_the_track_pass_last(self):
        setup = SETUP.read_text(encoding="utf-8")
        self.assertLess(setup.index('prefix="Lane"'), setup.index('prefix="Root"'), "alloy_study: the Gun lane, then the meadow")
        ground = GROUND.read_text(encoding="utf-8")
        body = ground[ground.index("def build_material("):ground.index("def run(")]
        self.assertLess(body.index("extra(mat)"), body.index("tread_pass().connect(mat, traffic_tex)"), "#1235's pass stays last")

    def test_names_the_game_reads(self):
        game = MAP_VIEW.read_text(encoding="utf-8")
        setup = SETUP.read_text(encoding="utf-8")
        for name in ("AlloyStrip", "AlloyArea"):
            self.assertRegex(game, rf'FName \w+\(TEXT\("{name}"\)\)')
            self.assertIn(f'"{name}"', setup)
        self.assertIn('TRIAL = "M_ValeGround_Alloy"', setup)
        self.assertIn("/Game/Environment/Vale/M_ValeGround_Alloy.M_ValeGround_Alloy", game)
        paint = BATTLE_VIEW.read_text(encoding="utf-8")
        self.assertIn('PAINT_TO = "/Game/Units/Vehicles/Run13/M_Vehicle_adc_Alloy"', setup)
        self.assertIn("/Game/Units/Vehicles/Run13/M_Vehicle_adc_Alloy.M_Vehicle_adc_Alloy", paint)
        self.assertIn('OnTurretName(TEXT("OnTurret"))', paint)
        self.assertIn('"OnTurret"', setup)

    def test_no_import_time_side_effects(self):
        setup = SETUP.read_text(encoding="utf-8")
        self.assertNotRegex(setup, r"(?m)^[A-Z_]+ = .*os\.environ", "environment read at import")
        self.assertIn('if __name__ in ("__main__", "__builtin__"):', setup)


if __name__ == "__main__":
    unittest.main()
