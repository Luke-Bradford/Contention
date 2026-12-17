"""Tests for crew_kit.py (#1031).

  python -m unittest discover -s tools/unreal -v
"""
import copy
import unittest

import crew_kit

SHA = "0" * 64


def model(faction="adc", family="gpmg", state="deployed"):
    lods = [{"level": n, "file": f"{faction}_{family}_{state}_lod{n}.glb", "sha256": SHA,
             "attach_m": {"muzzle": [0.71, 0.0, 0.333], "grip": [-0.085, 0.0, 0.245], "stock": [-0.345, 0.0, 0.3]},
             "bounds_m": [[-0.35, -0.235, 0.0], [0.71, 0.548, 0.44]]} for n in crew_kit.LODS]
    return {"faction": faction, "family": family, "state": state, "pivot": "ground", "lods": lods}


def back(faction, level):
    return {"faction": faction, "level": level, "file": f"at_empty_{faction}_lod{level}.fbx", "sha256": SHA}


class NamesTest(unittest.TestCase):
    def test_names_match_the_battle_views_paths(self):
        # ContentionCrewKit::PropPath and EmptyBackPath (ContentionCrewKitTests.cpp checks the same strings)
        self.assertEqual(crew_kit.asset_name("edp", "atgm_command", "deployed"), "SM_Crew_edp_atgm_command_deployed")
        self.assertEqual(crew_kit.empty_back_name("adc"), "SK_SoldierEmpty_adc_3")


class AxesTest(unittest.TestCase):
    def test_blender_left_is_unreal_negative_y(self):
        for got, want in zip(crew_kit.to_unreal_cm((0.71, 0.2, 0.333)), (71.0, -20.0, 33.3)):
            self.assertAlmostEqual(got, want)

    def test_bounds_swap_the_y_ends(self):
        lo, hi = crew_kit.bounds_cm([[-0.35, -0.235, 0.0], [0.71, 0.548, 0.44]])
        self.assertAlmostEqual(lo[1], -54.8)
        self.assertAlmostEqual(hi[1], 23.5)
        self.assertEqual((lo[0], hi[0], lo[2], hi[2]), (-35.0, 71.0, 0.0, 44.0))

    def test_a_glb_position_is_stored_x_z_minus_y(self):
        # Blender (1, 2, 3) is stored (1, 3, -2)
        self.assertEqual(crew_kit.gltf_to_blender((1.0, 3.0, -2.0)), (1.0, 2.0, 3.0))
        lo, hi = crew_kit.gltf_bounds_m((-1.0, 0.0, -0.5), (2.0, 0.4, 0.2))
        self.assertEqual(lo, (-1.0, -0.2, 0.0))
        self.assertEqual(hi, (2.0, 0.5, 0.4))

    def test_a_mirrored_import_is_caught(self):
        want = crew_kit.bounds_cm([[-0.35, -0.235, 0.0], [0.71, 0.548, 0.44]])
        self.assertEqual(crew_kit.bounds_problems("x", want, want), [])
        mirrored = ((want[0][0], -want[1][1], want[0][2]), (want[1][0], -want[0][1], want[1][2]))
        self.assertEqual(len(crew_kit.bounds_problems("x", want, mirrored)), 2)
        turned = ((-want[1][0], -want[1][1], 0.0), (-want[0][0], -want[0][1], 44.0))
        self.assertTrue(crew_kit.bounds_problems("x", want, turned))


class SocketsTest(unittest.TestCase):
    def test_sockets_in_unreal_cm(self):
        got = crew_kit.sockets_cm(model()["lods"][0])
        self.assertEqual([name for name, _ in got], ["Muzzle", "Grip", "Stock"])
        for a, b in zip(got[0][1], (71.0, 0.0, 33.3)):
            self.assertAlmostEqual(a, b)

    def test_a_launcher_has_only_a_muzzle(self):
        lod = {"attach_m": {"muzzle": [0.468, 0.0, 0.811]}}
        self.assertEqual([name for name, _ in crew_kit.sockets_cm(lod)], ["Muzzle"])


class ManifestTest(unittest.TestCase):
    def test_a_good_manifest_has_no_problems(self):
        m = {"models": [model(), model(state="carried"), model("edp", "atgm_command")]}
        self.assertEqual(crew_kit.check_props(m), [])

    def test_bad_records_are_named(self):
        bad_id = model(faction="../x")
        unknown = model(family="howitzer")
        missing_lod = model(faction="edp")
        missing_lod["lods"] = missing_lod["lods"][:2]
        no_muzzle = model(faction="psa")
        for lod in no_muzzle["lods"]:
            lod["attach_m"].pop("muzzle")
        path = model(faction="scu")
        path["lods"][1]["file"] = "../x.glb"
        found = crew_kit.check_props({"models": [bad_id, unknown, missing_lod, no_muzzle, path, copy.deepcopy(path)]})
        self.assertTrue(any("bad faction" in p for p in found))
        self.assertTrue(any("unknown family" in p for p in found))
        self.assertTrue(any("LODs" in p for p in found))
        self.assertTrue(any("no muzzle" in p for p in found))
        self.assertTrue(any("bare .glb" in p for p in found))
        self.assertTrue(any("listed twice" in p for p in found))


class BacksTest(unittest.TestCase):
    def test_three_lods_per_faction(self):
        recs = [back(f, n) for f in ("edp", "adc") for n in (2, 0, 1)]
        self.assertEqual(crew_kit.check_backs(recs), [])
        self.assertEqual(crew_kit.backs_by_faction(recs)["adc"],
                         ["at_empty_adc_lod0.fbx", "at_empty_adc_lod1.fbx", "at_empty_adc_lod2.fbx"])

    def test_a_missing_lod_or_path_is_named(self):
        recs = [back("adc", 0), back("adc", 1)]
        recs[0]["file"] = "x/at.fbx"
        found = crew_kit.check_backs(recs)
        self.assertTrue(any("LODs" in p for p in found))
        self.assertTrue(any("bare .fbx" in p for p in found))


if __name__ == "__main__":
    unittest.main()
