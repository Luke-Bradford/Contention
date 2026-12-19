"""Tests for the #1186 Coal binding: setup_hull_fire.py and setup_brew.py build M_HullFire and M_Brew from coal_shader.SHADERS
(tools/art/court/COAL.md) through tools/unreal/coal_material.py, and the exposure is corrected once. Reads the files as text and loads
Codex's pure shader modules: no engine needed.

  python -m unittest discover -s tools/unreal -v
"""
import importlib.util
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
        return fh.read()


def codex(name):
    """A private instance of one of Codex's pure modules (coal_shader imports brew, eject, hull_fire... by name)."""
    if COURT not in sys.path:
        sys.path.insert(0, COURT)
    spec = importlib.util.spec_from_file_location(f"codex_{name}", os.path.join(COURT, f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


COAL = codex("coal_shader")
HULL_SHADER = codex("hull_shader")
BREW_SHADER = codex("brew_shader")
BINDING = read("tools", "unreal", "coal_material.py")
SETUP_HULL = read("tools", "unreal", "setup_hull_fire.py")
SETUP_BREW = read("tools", "unreal", "setup_brew.py")
HULL_IMPORT = read("tools", "art", "court", "hull_import.py")
BREW_IMPORT = read("tools", "art", "court", "brew_import.py")
HULL_HEADER = read("Source", "Contention", "Public", "ContentionHullFire.h")


class CoalBinding(unittest.TestCase):
    def test_gain_is_coals_and_applied_once(self):
        gain = re.search(r'^GAIN = "([^"]+)"', BINDING, re.M)
        self.assertIsNotNone(gain)
        self.assertEqual("*" + gain.group(1), COAL.GAIN)
        for name in ("HullFire", "Brew"):
            self.assertEqual(COAL.SHADERS[name].count(gain.group(1)), 1, name)

    def test_coal_replaces_the_shaders_the_builders_use_today(self):
        # The builders read a module global SHADERS (imported from hull_shader / brew_shader) and hand it to make(): swapping that
        # global on the private instance is what changes the material. A builder that picked its shader another way would make
        # the swap a silent no-op, so pin both halves.
        self.assertRegex(HULL_IMPORT, r"(?m)^from hull_shader import SHADERS$")
        self.assertRegex(BREW_IMPORT, r"(?m)^from brew_shader import SHADERS$")
        self.assertIn("make(NAME, field, root=ROOT, slots=SLOTS, shaders=SHADERS, fallout=smoke)", HULL_IMPORT)
        self.assertIn("make(NAME, hot, root=ROOT, slots=SLOTS, shaders=SHADERS, fallout=smoke, ignition=gas)", BREW_IMPORT)
        self.assertIn("HullFire", HULL_SHADER.SHADERS)
        self.assertIn("Brew", BREW_SHADER.SHADERS)
        for name, old in (("HullFire", HULL_SHADER.SHADERS), ("Brew", BREW_SHADER.SHADERS)):
            self.assertNotEqual(COAL.SHADERS[name], old[name])
            self.assertNotIn("OneOverPreExposure", old[name])
        for setup in (SETUP_HULL, SETUP_BREW):
            self.assertIn("coal().use(module, module.NAME)", setup)
        self.assertIn("builder.SHADERS = shaders()", BINDING)

    def test_material_only_remake_reads_what_the_full_build_reads(self):
        # remake() calls make(name, field, ..., fallout=..., ignition=...) with the same volumes as the builders' run().
        self.assertIn('coal().remake(hull, hull.NAME, OUT, f"{OUT}/V_HullFire", COLUMN)', SETUP_HULL)
        self.assertIn('coal().remake(brew, brew.NAME, OUT, f"{HULL}/V_HullFire", COLUMN, ignition=f"{OUT}/V_Brew")', SETUP_BREW)
        self.assertIn("builder.make(name, builder.asset(field), root=out, slots=builder.SLOTS, shaders=builder.SHADERS,", BINDING)
        self.assertIn('hot = asset(hull_import.ROOT+\'/V_HullFire\')', BREW_IMPORT)
        # The force delete is guarded by a referencer query that scans /Game first (a commandlet's registry can be empty).
        self.assertIn("others = referencers(path)", BINDING)
        self.assertIn('registry.scan_paths_synchronous(["/Game"], False)', BINDING)
        self.assertIn("gas = volume(tex, NAME, root=ROOT, dims=DIMS)", BREW_IMPORT)

    def test_check_runs_after_the_restart(self):
        self.assertIn('coal().check(eal.load_asset(f"{OUT}/M_HullFire"), hull.NAME)', SETUP_HULL)
        self.assertIn('coal().check(eal.load_asset(f"{OUT}/M_Brew"), brew.NAME)', SETUP_BREW)

    def test_cpp_adds_no_second_exposure_correction(self):
        # COAL.md: Sky = 1 and no inverse adaptation or exposure factor on top of the shader's own.
        sky = re.search(r"inline constexpr float Sky = ([^;]+);", HULL_HEADER)
        self.assertIsNotNone(sky)
        self.assertEqual(float(sky.group(1).rstrip("f")), 1.0)
        for path in (("Source", "Contention", "Private", "ContentionHullFire.cpp"),
                     ("Source", "Contention", "Private", "ContentionBrew.cpp"),
                     ("Source", "Contention", "Public", "ContentionHullFire.h"),
                     ("Source", "Contention", "Public", "ContentionBrew.h")):
            self.assertNotRegex(read(*path), r"(?i)exposure", "/".join(path))


if __name__ == "__main__":
    unittest.main()
