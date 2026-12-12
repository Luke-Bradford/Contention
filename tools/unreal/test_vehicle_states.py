"""Tests for vehicle_states.py (#628).

  python -m unittest discover -s tools/unreal -v
"""
import copy
import unittest

import vehicle_states


def record(family="mbt", faction="adc"):
    lods = {lod: {"file": f"assets/x/{lod}.glb"} for lod in vehicle_states.LODS}
    return {"family": family, "faction": faction, "turret_ring_m": [0.35, 0.0, 1.87],
            "states": {state: {"lods": copy.deepcopy(lods)} for state in vehicle_states.STATES}}


class NamesTest(unittest.TestCase):
    def test_asset_names_follow_the_battle_views_part_paths(self):
        self.assertEqual(vehicle_states.asset_name("adc_mbt", "hull", "intact"), "SM_adc_mbt_Hull")
        self.assertEqual(vehicle_states.asset_name("adc_mbt", "turret", "intact"), "SM_adc_mbt_Turret")
        self.assertEqual(vehicle_states.asset_name("adc_mbt", "hull", "damaged"), "SM_adc_mbt_Hull_Damaged")
        self.assertEqual(vehicle_states.asset_name("adc_mbt", "turret", "damaged"), "SM_adc_mbt_Turret_Damaged")
        self.assertEqual(vehicle_states.asset_name("adc_mbt", "hull", "knocked_out"), "SM_adc_mbt_Hull_Wreck")

    def test_a_wreck_has_no_turret_of_its_own(self):
        self.assertIsNone(vehicle_states.asset_name("adc_mbt", "turret", "knocked_out"))

    def test_no_two_parts_share_an_asset_name(self):
        names = [vehicle_states.asset_name("adc_mbt", part, state) for state in vehicle_states.STATES
                 for part in ("hull", "turret")]
        names = [n for n in names if n]
        self.assertEqual(len(names), len(set(names)))   # #602: one id, one model

    def test_ids_that_would_reach_a_path_are_refused(self):
        for bad in ("", "../x", "Adc_mbt", "adc mbt", "adc_mbt\n", None, "1abc"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                vehicle_states.check_unit(bad)
        with self.assertRaises(ValueError):
            vehicle_states.asset_name("adc_mbt", "gun", "intact")
        with self.assertRaises(ValueError):
            vehicle_states.asset_name("adc_mbt", "hull", "burnt")
        with self.assertRaises(ValueError):
            vehicle_states.file_name("adc_mbt", "intact", "hull", "3")

    def test_file_names_differ_by_state_part_and_lod(self):
        names = {vehicle_states.file_name("adc_mbt", s, p, l) for s in vehicle_states.STATES for p in ("hull", "turret")
                 for l in vehicle_states.LODS}
        self.assertEqual(len(names), 18)


class SplitTest(unittest.TestCase):
    def test_turret_and_weapon_are_the_turret_whatever_blender_appends(self):
        hull, turret = vehicle_states.split_names(["hull", "turret", "weapon", "track_l", "roadwheel_l1", "turret.001",
                                                   "turret_pivot_x", "residue", "debris"])
        self.assertEqual(turret, ["turret", "weapon", "turret.001"])
        self.assertEqual(hull, ["hull", "track_l", "roadwheel_l1", "turret_pivot_x", "residue", "debris"])

    def test_the_ring_becomes_an_unreal_socket_offset(self):
        for got, want in zip(vehicle_states.ring_unreal_cm([0.87, -0.29, 2.45]), (87.0, 29.0, 245.0)):
            self.assertAlmostEqual(got, want, places=6)

    def test_material_kinds_by_family_and_suffix(self):
        self.assertEqual(vehicle_states.material_kind("mbt", "mbt_vehicle"), "vehicle")
        self.assertEqual(vehicle_states.material_kind("mbt", "mbt_ground_residue"), "residue")
        self.assertEqual(vehicle_states.material_kind("mbt", "mbt_ground_residue.001"), "residue")
        self.assertEqual(vehicle_states.material_kind("mbt", "mbt_ground_residue_1"), "residue")
        self.assertIsNone(vehicle_states.material_kind("mbt", "ltv_vehicle"))
        self.assertIsNone(vehicle_states.material_kind("mbt", "mbt_vehicles"))

    def test_the_wreck_wears_the_wreck_atlas_and_the_rest_their_faction(self):
        self.assertEqual(vehicle_states.texture_set("knocked_out", "edp"), "wreck")
        self.assertEqual(vehicle_states.texture_set("damaged", "edp"), "edp")
        self.assertEqual(vehicle_states.texture_set("intact", "adc"), "adc")
        with self.assertRaises(ValueError):
            vehicle_states.texture_set("intact", "xyz")


class MotionTest(unittest.TestCase):
    def test_wheels_and_the_gun_move_and_belts_and_hulls_do_not(self):
        for name in ("wheel_l1", "wheel_r4.001", "roadwheel_l7", "idler_r", "drive_l"):
            self.assertEqual(vehicle_states.motion_kind(name), "wheel", name)
        for name in ("weapon", "weapon.001"):
            self.assertEqual(vehicle_states.motion_kind(name), "gun", name)
        for name in ("hull", "turret", "track_l", "track_r.001", "debris", "residue", "wheelhouse", "weaponry", "wheel_"):
            self.assertIsNone(vehicle_states.motion_kind(name), name)


class JobsTest(unittest.TestCase):
    def test_every_unit_state_and_lod_is_a_job_and_only_two_states_have_turrets(self):
        manifest = {"assets": {"adc_mbt": record(), "edp_ltv": record("ltv", "edp")}}
        jobs = vehicle_states.jobs(manifest)
        self.assertEqual(len(jobs), 2 * 3 * 3)
        self.assertEqual({j["state"] for j in jobs if j["turret"]}, {"intact", "damaged"})
        self.assertEqual(len({(j["unit"], j["state"], j["lod"]) for j in jobs}), len(jobs))

    def test_a_missing_lod_or_ring_is_refused(self):
        rec = record()
        del rec["states"]["damaged"]["lods"]["2"]
        with self.assertRaises(ValueError):
            vehicle_states.jobs({"assets": {"adc_mbt": rec}})
        rec = record()
        rec["turret_ring_m"] = [0, 0]
        with self.assertRaises(ValueError):
            vehicle_states.jobs({"assets": {"adc_mbt": rec}})
        with self.assertRaises(ValueError):
            vehicle_states.jobs({"assets": {}})

    def test_the_real_hand_over_has_the_slice_roster_if_it_is_there(self):
        import json
        import os
        path = "D:/Contention/work/assets-r13-army/manifest.json"
        if not os.path.isfile(path):
            self.skipTest("the hand-over is on the home server only")
        with open(path, encoding="utf-8") as f:
            jobs = vehicle_states.jobs(json.load(f))
        self.assertEqual(sorted({j["unit"] for j in jobs}), sorted(f"{f}_{c}" for f in ("adc", "edp")
                                                                     for c in ("ltv", "apc", "ifv", "mbt")))


if __name__ == "__main__":
    unittest.main()
