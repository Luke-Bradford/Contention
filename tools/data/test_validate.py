"""Tests for tools/data/validate.py. Run: python -m unittest discover -s tools/data -v"""
import contextlib
import copy
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate  # noqa: E402


def run_main_on_copy(edit):
    """validate.main() on a temporary copy of data/ changed by edit(folder): (exit code, printed lines)."""
    with tempfile.TemporaryDirectory() as d:
        data = Path(d) / "data"
        shutil.copytree(validate.DATA, data)
        edit(data)
        out = io.StringIO()
        with mock.patch.object(validate, "DATA", data), contextlib.redirect_stdout(out):
            code = validate.main()
    return code, out.getvalue().splitlines()


class RoleGaps(unittest.TestCase):
    def test_full_coverage_is_clean(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "a", "role": "mbt"}]
        self.assertEqual(validate.role_gaps(units, ["a"], ["rifle", "mbt"]), [])

    def test_missing_role_is_named_per_faction(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "b", "role": "mbt"}]
        self.assertEqual(validate.role_gaps(units, ["a", "b"], ["rifle", "mbt"]), [
            "units.csv: faction 'a' has no unit in core role 'mbt'",
            "units.csv: faction 'b' has no unit in core role 'rifle'",
        ])

    def test_role_of_another_faction_does_not_count(self):
        self.assertEqual(len(validate.role_gaps([{"faction": "b", "role": "uav"}], ["a"], ["uav"])), 1)

    def test_extra_roles_are_fine(self):
        units = [{"faction": "a", "role": "rifle"}, {"faction": "a", "role": "ew"}]
        self.assertEqual(validate.role_gaps(units, ["a"], ["rifle"]), [])


class MissingKeys(unittest.TestCase):
    def test_lists_absent_values_in_enum_order(self):
        rows = [{"class": "road"}, {"class": "open"}]
        self.assertEqual(validate.missing_keys(rows, "class", ["open", "road", "water", "marsh"]), ["water", "marsh"])

    def test_complete_table_is_clean(self):
        self.assertEqual(validate.missing_keys([{"id": "foot"}], "id", ["foot"]), [])


class CombatRules(unittest.TestCase):
    """#82: cross-checks on data/combat_rules.json, on mutated copies of the real file."""

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.terrain = validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"]
        self.classes = validate.load_schema("units.schema.json")["properties"]["class"]["enum"]

    def check(self):
        return validate.combat_rules_errors(self.doc, self.terrain, self.classes)

    def test_repository_file_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_missing_terrain_class_fails(self):
        del self.doc["terrain"]["marsh"]
        self.assertIn("combat_rules.json: terrain has no entry for 'marsh'", self.check())

    def test_new_unit_class_without_rules_fails(self):
        self.classes = self.classes + ["tank"]
        self.assertIn("combat_rules.json: unit_classes has no entry for 'tank'", self.check())

    def test_unknown_class_in_rules_fails(self):
        self.doc["unit_classes"]["tank"] = dict(self.doc["unit_classes"]["infantry"])
        self.assertIn("combat_rules.json: unit_classes: 'tank' is not a known class", self.check())

    def test_pinned_exit_above_enter_fails(self):
        self.doc["suppression"]["states"]["pinned"]["exit"] = 70
        self.assertIn("combat_rules.json: suppression.states.pinned: exit must be below enter", self.check())

    def test_pinned_must_sit_above_suppressed(self):
        st = self.doc["suppression"]["states"]
        st["pinned"]["enter"] = st["suppressed"]["enter"]
        self.assertIn("combat_rules.json: suppression.states.pinned.enter must be above suppressed.enter", self.check())

    def test_broken_thresholds_must_be_ordered_under_cap(self):
        self.doc["suppression"]["broken"]["enter_mean"] = self.doc["suppression"]["cap"] + 1
        self.assertIn("combat_rules.json: suppression.broken needs exit_mean < enter_mean <= suppression.cap", self.check())

    def test_ground_class_needs_spotting(self):
        self.doc["unit_classes"]["infantry"]["spot_range_m"] = 0
        self.assertEqual(self.check(), ["combat_rules.json: unit_classes.infantry: ground classes need "
                                        "spot_range_m > 0 and signature > 0"])

    def test_air_class_may_have_no_spotting(self):
        air = [k for k, v in self.doc["unit_classes"].items() if v["air"]]
        if not air:
            self.skipTest("no air class in the data")
        self.doc["unit_classes"][air[0]]["spot_range_m"] = 0
        self.assertEqual(self.check(), [])

    def test_hedge_cover_outside_enum_fails_schema(self):
        from jsonschema import Draft202012Validator
        self.doc["features"]["hedge"]["cover"] = "medium"
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertTrue(list(Draft202012Validator(schema).iter_errors(self.doc)))

    def test_pinned_enter_above_cap_fails(self):
        s = self.doc["suppression"]
        s["states"]["pinned"]["enter"] = s["cap"] + 1
        self.assertIn("combat_rules.json: suppression.states.pinned.enter must not exceed suppression.cap",
                      self.check())

    def test_pinned_exit_must_sit_above_suppressed_exit(self):
        st = self.doc["suppression"]["states"]
        st["pinned"]["exit"] = st["suppressed"]["exit"]
        self.assertIn("combat_rules.json: suppression.states.pinned.exit must be above suppressed.exit",
                      self.check())


class VehicleDamage(unittest.TestCase):
    """#148: cross-checks on combat_rules.json vehicle_damage (vehicles.md §8), exact error lists."""

    W = "combat_rules.json: vehicle_damage"

    def setUp(self):
        import csv
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.vd = self.doc["vehicle_damage"]
        with open(data / "weapons.csv", encoding="utf-8", newline="") as f:
            self.kinds = {r["id"]: r["kind"] for r in csv.DictReader(f)}
        self.factions = {f["id"] for f in json.loads((data / "factions.json").read_text(encoding="utf-8"))["factions"]}
        load_errors: list[str] = []
        self.units = {u["id"]: u for u in validate.load_rows("units.csv", "units.schema.json", load_errors)}
        self.assertEqual(load_errors, [])

    def check(self, factions="repo", units="repo"):
        return validate.vehicle_damage_errors(self.doc, self.kinds, self.factions if factions == "repo" else factions,
                                              self.units if units == "repo" else units)

    def test_repository_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_outcome_weights_must_sum_to_100(self):
        self.vd["outcomes"]["front"]["no_effect"] -= 1
        self.assertEqual(self.check(), [f"{self.W}.outcomes.front: weights sum to 99, not 100"])

    def test_top_attack_weapon_must_exist(self):
        self.vd["top_attack_weapons"] = ["rifle_9999"]
        self.assertEqual(self.check(), [f"{self.W}.top_attack_weapons: unknown weapon 'rifle_9999'"])

    def test_top_attack_weapon_must_be_direct_fire(self):
        self.vd["top_attack_weapons"] = ["mortar_81"]
        self.assertEqual(self.check(), [f"{self.W}.top_attack_weapons: 'mortar_81' is kind 'he', not direct fire"])

    def test_crew_must_cover_ground_vehicle_classes_exactly(self):
        del self.vd["crew"]["aa"]
        self.vd["crew"]["infantry"] = 1
        self.assertEqual(self.check(), [f"{self.W}.crew has no entry for vehicle class 'aa'",
                                        f"{self.W}.crew: 'infantry' is not a ground vehicle class"])

    def test_crew_units_must_match_factions(self):
        del self.vd["crew_units"]["iof"]
        self.vd["crew_units"]["xyz"] = "xyz_vehicle_crew"
        self.assertEqual(self.check(), [f"{self.W}.crew_units has no entry for faction 'iof'",
                                        f"{self.W}.crew_units: 'xyz' is not a faction"])

    def test_crew_units_skipped_when_factions_unknown(self):
        del self.vd["crew_units"]["iof"]
        self.assertEqual(self.check(factions=None), [])

    # Check 4b (#152, vehicles.md §8.11): each crew_units value is a units.csv crew row of that faction.
    def test_crew_unit_must_exist(self):
        self.vd["crew_units"]["adc"] = "adc_nobody"
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_nobody' is not a units.csv id",
                                        f"units.csv: 'adc_vehicle_crew' has role 'crew' but is not named in "
                                        f"{self.W}.crew_units"])

    def test_crew_unit_must_be_of_that_faction(self):
        self.vd["crew_units"]["adc"], self.vd["crew_units"]["edp"] = "edp_vehicle_crew", "adc_vehicle_crew"
        self.assertEqual(self.check(), [
            f"{self.W}.crew_units.adc: 'edp_vehicle_crew' belongs to faction 'edp', not 'adc'",
            f"{self.W}.crew_units.edp: 'adc_vehicle_crew' belongs to faction 'adc', not 'edp'"])

    def test_crew_unit_must_be_infantry(self):
        self.units["adc_vehicle_crew"]["class"] = "mbt"
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_vehicle_crew' has class 'mbt', not 'infantry'"])

    def test_crew_unit_must_have_role_crew(self):
        self.units["adc_vehicle_crew"]["role"] = "rifle"
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_vehicle_crew' has role 'rifle', not 'crew'"])

    def test_crew_unit_size_must_hold_the_largest_crew(self):
        largest = max(self.vd["crew"].values())
        self.units["adc_vehicle_crew"]["size"] = largest - 1
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_vehicle_crew' has size {largest - 1}, "
                                        f"below the largest crew ({largest})"])

    def test_crew_unit_size_equal_to_largest_crew_passes(self):
        self.units["adc_vehicle_crew"]["size"] = max(self.vd["crew"].values())
        self.assertEqual(self.check(), [])

    def test_crew_unit_first_weapon_must_be_direct_fire(self):
        self.units["adc_vehicle_crew"]["weapons"] = ["mortar_81", "rifle_556"]
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_vehicle_crew': first weapon 'mortar_81' "
                                        "is not a direct-fire weapon"])

    def test_crew_unit_without_weapons_fails(self):
        self.units["adc_vehicle_crew"]["weapons"] = []
        self.assertEqual(self.check(), [f"{self.W}.crew_units.adc: 'adc_vehicle_crew': first weapon 'None' "
                                        "is not a direct-fire weapon"])

    def test_every_crew_role_row_must_be_named(self):
        self.units["adc_spare_crew"] = dict(self.units["adc_vehicle_crew"], id="adc_spare_crew")
        self.assertEqual(self.check(), [f"units.csv: 'adc_spare_crew' has role 'crew' but is not named in "
                                        f"{self.W}.crew_units"])

    def test_crew_unit_checks_skipped_without_units(self):
        self.vd["crew_units"]["adc"] = "adc_nobody"
        self.assertEqual(self.check(units=None), [])

    def test_crew_unit_checks_skipped_when_factions_unknown(self):
        self.vd["crew_units"]["adc"] = "adc_nobody"
        self.assertEqual(self.check(factions=None), [])

    def test_crew_row_of_a_faction_missing_from_crew_units_is_reported_once(self):
        del self.vd["crew_units"]["iof"]  # 4a reports the missing key; 4b does not add "iof_vehicle_crew unnamed"
        self.assertEqual(self.check(), [f"{self.W}.crew_units has no entry for faction 'iof'"])

    def test_side_arc_must_not_be_empty(self):
        self.vd["front_half_arc_deg"], self.vd["rear_half_arc_deg"] = 90, 90
        self.assertEqual(self.check(),
                         [f"{self.W}: front_half_arc_deg + rear_half_arc_deg must be below 180 (no side arc left)"])

    def test_brewed_up_survival_not_above_knocked_out(self):
        self.vd["bail_survive"]["brewed_up"] = 0.8
        self.assertEqual(self.check(), [f"{self.W}.bail_survive: brewed_up must not exceed knocked_out"])


class HighExplosive(unittest.TestCase):
    """#184: cross-checks on combat_rules.json `he` (indirect-fire.md §2), exact error lists."""

    W = "combat_rules.json: he"

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.he = self.doc["he"]
        errors = []
        rows = validate.load_rows("weapons.csv", "weapons.schema.json", errors)
        self.assertEqual(errors, [])
        self.weapons = {w["id"]: w for w in rows}  # fresh rows per test: safe to mutate

    def check(self):
        return validate.he_errors(self.doc, self.weapons)

    def test_repository_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def grenade(self):
        # #850's frag_grenade is a kind-he weapon whose numbers live in destruction_v2.grenade, so the data lists
        # it in he.not_yet. Keyed off the weapons.csv row; the row and the not_yet entry must come together.
        errors = []
        ids = {w["id"] for w in validate.load_rows("weapons.csv", "weapons.schema.json", errors)}
        self.assertEqual(errors, [])
        has_row = "frag_grenade" in ids
        self.assertEqual(has_row, "frag_grenade" in self.he.get("not_yet", []),
                         "the frag_grenade row and its he.not_yet entry land together (#850)")
        return ["frag_grenade"] if has_row else []

    def test_unknown_weapon_and_both_lists_fail(self):                     # 1
        self.he["not_yet"] = ["breach_charge", *self.grenade(), "mortar_81", "rifle_9999"]
        self.assertEqual(self.check(), [f"{self.W}: unknown weapon 'rifle_9999'",
                                        f"{self.W}: 'mortar_81' is in both weapons and not_yet"])

    def test_every_he_weapon_is_listed(self):                              # 2
        self.he["not_yet"] = self.grenade()
        self.doc.pop("breach", None)  # once #447 adds it, breach.weapon is breach_charge's third home (#446)
        self.assertEqual(self.check(), [f"{self.W}: kind-he weapon 'breach_charge' is in neither weapons nor "
                                        "not_yet, and is not breach.weapon"])

    def test_breach_weapon_is_a_home_for_a_he_weapon(self):                # 2, engineers.md §18 check 1 (#446)
        # #448 takes breach_charge out of not_yet: being breach.weapon is then what lists it.
        self.he["not_yet"] = self.grenade()
        self.doc["breach"] = {"weapon": "breach_charge"}
        self.assertEqual(self.check(), [])
        self.doc["breach"]["weapon"] = "mortar_81"  # another weapon as breach.weapon does not list breach_charge
        self.assertEqual(self.check(), [f"{self.W}: kind-he weapon 'breach_charge' is in neither weapons nor "
                                        "not_yet, and is not breach.weapon"])

    def test_delivery_must_match_kind(self):                               # 3
        self.he["weapons"]["cannon_105"]["delivery"] = "direct"
        self.weapons["agl_40"]["kind"] = "cannon"
        self.assertEqual(self.check(), [f"{self.W}.weapons.agl_40: delivery 'direct' needs kind 'he', not 'cannon'",
                                        f"{self.W}.weapons.cannon_105: delivery 'direct' needs kind 'he', not 'cannon'"])

    def test_blast_radii_must_be_ordered(self):                            # 4
        self.he["weapons"]["mortar_81"]["outer_m"] = 3  # == inner_m
        self.assertEqual(self.check(),
                         [f"{self.W}.weapons.mortar_81: needs vehicle_hit_m <= inner_m < outer_m <= supp_radius_m"])

    def test_indirect_min_range_and_spread(self):                          # 5
        self.he["weapons"]["mortar_81"]["min_range_m"] = 5000  # == range_m
        self.he["weapons"]["mortar_120"]["spread_final_m"] = 61
        self.assertEqual(self.check(), [f"{self.W}.weapons.mortar_81: min_range_m 5000 must be below range_m 5000",
                                        f"{self.W}.weapons.mortar_120: spread_final_m must not exceed spread_first_m"])

    def test_direct_spread_ordered(self):                                  # 6
        self.he["weapons"]["agl_40"]["spread_near_m"] = 16
        self.assertEqual(self.check(), [f"{self.W}.weapons.agl_40: spread_near_m must not exceed spread_far_m"])

    def test_cover_exposure_keys_match_cover(self):                        # 7
        del self.he["cover_exposure"]["light"]
        self.assertEqual(self.check(), [f"{self.W}.cover_exposure keys ['heavy', 'none'] must equal cover keys "
                                        "['heavy', 'light', 'none']"])


class Smoke(unittest.TestCase):
    """#194: cross-checks on combat_rules.json `smoke` (combat.md §6), exact error lists."""

    W = "combat_rules.json: smoke"

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.sm = self.doc["smoke"]
        errors = []
        units = validate.load_rows("units.csv", "units.schema.json", errors)
        self.assertEqual(errors, [])
        self.units = {u["id"]: u["class"] for u in units}

    def check(self):
        return validate.smoke_errors(self.doc, self.units)

    def test_repository_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_carrier_must_be_a_ground_class(self):                         # 1
        self.sm["carriers"]["drone"] = {"source": "none", "charges": 0}
        self.sm["carriers"]["boat"] = {"source": "none", "charges": 0}
        self.assertEqual(self.check(), [f"{self.W}.carriers.drone: air classes cannot carry smoke",
                                        f"{self.W}.carriers.boat: not a unit class"])

    def test_source_must_fit_the_class(self):                              # 2
        self.sm["carriers"]["mbt"]["source"] = "grenade"
        self.sm["carriers"]["infantry"]["source"] = "discharger"
        self.assertEqual(self.check(),
                         [f"{self.W}.carriers.infantry: source 'discharger' needs a crewed vehicle class, not 'infantry'",
                          f"{self.W}.carriers.mbt: source 'grenade' needs a class that uses cover, not 'mbt'"])

    def test_override_uses_the_unit_class(self):                           # 2 via overrides
        self.sm["unit_overrides"]["adc_ltv"] = {"source": "discharger", "charges": 1}  # truck: crewed
        self.sm["unit_overrides"]["adc_mbt"] = {"source": "grenade", "charges": 1}
        self.assertEqual(self.check(),
                         [f"{self.W}.unit_overrides.adc_mbt: source 'grenade' needs a class that uses cover, not 'mbt'"])

    def test_override_must_be_a_unit(self):                                # 3
        self.sm["unit_overrides"]["adc_nothing"] = {"source": "none", "charges": 0}
        self.assertEqual(self.check(), [f"{self.W}.unit_overrides.adc_nothing: not a units.csv id"])

    def test_none_iff_zero_charges(self):                                  # 4
        self.sm["carriers"]["engineer"] = {"source": "none", "charges": 2}
        self.sm["carriers"]["apc"]["charges"] = 0
        self.assertEqual(self.check(), [f"{self.W}.carriers.engineer: source 'none' if and only if charges is 0",
                                        f"{self.W}.carriers.apc: source 'none' if and only if charges is 0"])

    def test_shells_are_indirect_he(self):                                 # 5
        self.sm["shells"]["agl_40"] = dict(self.sm["shells"]["mortar_81"])
        self.assertEqual(self.check(), [f"{self.W}.shells.agl_40: not an indirect he weapon"])

    def test_cloud_radius_and_timing(self):                                # 6
        self.sm["sources"]["grenade"]["radius_m"] = 7
        self.sm["shells"]["mortar_81"]["fade_s"] = 115  # 6 + 115 > 120
        self.assertEqual(self.check(),
                         [f"{self.W}.sources.grenade: radius_m 7 must be even (whole 2 m cells)",
                          f"{self.W}.shells.mortar_81: build_s + fade_s must not exceed life_s"])

    def test_discharger_offsets_point_forward(self):                       # 7
        self.sm["sources"]["discharger"]["offsets_m"][1] = [0, 15]
        self.assertEqual(self.check(), [f"{self.W}.sources.discharger.offsets_m[1]: forward_m must be above 0"])


class OpponentAi(unittest.TestCase):
    """#206: combat_rules.json `ai.default_level` must name a level (opponent-ai.md §12), exact error lists."""

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.ai = self.doc["ai"]

    def test_repository_block_is_clean(self):
        self.assertEqual(validate.ai_errors(self.doc), [])

    def test_default_level_must_be_a_level(self):
        self.ai["levels"]["hard"] = self.ai["levels"]["normal"]
        self.ai["default_level"] = "veteran"
        self.assertEqual(validate.ai_errors(self.doc),
                         ["combat_rules.json: ai.default_level 'veteran' is not a level (levels: ['hard', 'normal'])"])

    def test_any_named_level_is_accepted(self):
        self.ai["levels"]["hard"] = self.ai["levels"]["normal"]
        self.ai["default_level"] = "hard"
        self.assertEqual(validate.ai_errors(self.doc), [])


class Garrison(unittest.TestCase):
    """#224: buildings.md §18 checks on map 01 and combat_rules.json `garrison`, exact error lists."""

    W = "maps/greybox_01/map.json"

    def setUp(self):
        import copy
        import map_checks
        self.mc = map_checks
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.g = self.doc["garrison"]
        self.map = copy.deepcopy(json.loads((data / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8")))
        errors = []
        self.mult_foot = {r["class"]: r["mult_foot"]
                          for r in validate.load_complete_table("terrain.csv", "terrain.schema.json", "class", errors)[0]}
        self.assertEqual(errors, [])

    def check(self):
        return self.mc.garrison_map_errors(self.map, "greybox_01", self.g, self.mult_foot)

    def feature(self, fid):
        return next(f for f in self.map["features"] if f["id"] == fid)

    def test_rasterisation_matches_maps_md_examples(self):                 # maps.md §5, T-MAP-1
        self.assertEqual(self.mc.polygon_cells([(0, 0), (4, 0), (4, 4), (0, 4)], 64), {(0, 0), (1, 0), (0, 1), (1, 1)})
        self.assertEqual(self.mc.polygon_cells([(1, 1), (5, 1), (5, 5), (1, 5)], 64), {(0, 0), (1, 0), (0, 1), (1, 1)})
        tri = {(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (0, 2)}
        self.assertEqual(self.mc.polygon_cells([(0, 0), (8, 0), (0, 8)], 64), tri)
        self.assertEqual(self.mc.polygon_cells([(0, 8), (8, 0), (0, 0)], 64), tri)
        self.assertEqual(self.mc.line_cells([(1, 1), (9, 1)], 1, 64), {(x, y) for x in range(6) for y in range(2)})

    def test_walk_visits_both_side_cells_at_a_corner(self):                # combat.md §1.1
        self.assertEqual(self.mc.walk((0, 0), (2, 2)), [(0, 0), (1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2)])
        self.assertEqual(self.mc.walk((3, 0), (0, 0)), [(3, 0), (2, 0), (1, 0), (0, 0)])

    def test_map_01_matches_the_buildings_md_table(self):                  # buildings.md §3, T-BLD-1
        oracle = [("farmhouse", 44, 2, 14, 25, 50, 29), ("farm_barn", 78, 2, 24, 34, 68, 38),
                  ("farm_shed", 24, 1, 4, 16, 16, 20), ("village_house_1", 36, 2, 12, 23, 46, 27),
                  ("village_house_2", 39, 2, 13, 25, 50, 29), ("village_church", 63, 3, 24, 32, 96, 36),
                  ("village_house_3", 45, 2, 15, 27, 54, 31), ("village_house_4", 36, 2, 12, 23, 46, 27),
                  ("village_shop", 51, 2, 17, 27, 54, 31), ("village_house_5", 37, 2, 12, 24, 48, 28),
                  ("village_workshop", 72, 1, 12, 33, 33, 37),
                  ("village_cottage", 12, 1, 2, 10, 10, 14), ("village_barn", 24, 2, 8, 16, 32, 20),
                  ("field_barn_e", 24, 2, 8, 16, 32, 20), ("field_barn_n", 24, 2, 8, 16, 32, 20)]
        rows = self.mc.building_table(self.map, self.g, self.mult_foot)
        self.assertEqual([tuple(r.values()) for r in rows], oracle)
        self.assertEqual(sum(r["cells"] for r in rows), 609)
        self.assertEqual(self.check(), [])

    def test_buildings_must_not_share_a_cell(self):                        # 1
        self.feature("farm_shed")["polygon"] = [[176, 400], [192, 400], [192, 412], [176, 412]]
        self.assertEqual(self.check(), [f"{self.W}: buildings 'farmhouse' and 'farm_shed' share cell (88, 200)"])

    def test_building_ringed_by_water_has_no_door(self):                   # 2
        self.map["terrain"].append({"id": "moat", "class": "water",
                                    "polygon": [[170, 354], [198, 354], [198, 378], [170, 378]]})
        self.assertEqual(self.check(), [f"{self.W}: building 'farm_shed' has no door cell"])

    def test_wall_cells_are_not_doors_but_road_gaps_are(self):             # 2, maps.md §3 step 3
        ring = [[177, 361], [191, 361], [191, 371], [177, 371], [177, 361]]  # the shed's 20 door cells
        self.map["features"].append({"id": "shed_wall", "type": "wall", "line": ring})
        self.assertEqual(self.check(), [f"{self.W}: building 'farm_shed' has no door cell"])
        self.map["terrain"].append({"id": "shed_lane", "class": "track", "half_width_cells": 0,
                                    "line": [[170, 365], [176, 365]]})
        self.assertEqual(self.check(), [])

    def test_window_slots_must_cover_capacity(self):                       # 3
        self.g["m2_per_soldier"], self.g["max_capacity"] = 4, 30
        # slots = facade x floors, so too few slots always means too few facade cells too (#296, check 4).
        floor = "(a full garrison must fit on the ground floor)"
        self.assertEqual(self.check(), [
            f"{self.W}: building 'farmhouse': 25 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'farm_shed': 16 window slots < capacity 24",
            f"{self.W}: building 'farm_shed': 16 facade cells < capacity 24 {floor}",
            f"{self.W}: building 'village_house_1': 23 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_house_2': 25 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_house_3': 27 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_house_4': 23 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_shop': 27 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_house_5': 24 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'village_cottage': 10 window slots < capacity 12",
            f"{self.W}: building 'village_cottage': 10 facade cells < capacity 12 {floor}",
            f"{self.W}: building 'village_barn': 16 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'field_barn_e': 16 facade cells < capacity 30 {floor}",
            f"{self.W}: building 'field_barn_n': 16 facade cells < capacity 30 {floor}"])

    def test_rules_door_radius_and_reslot_hold(self):                      # 4
        self.assertEqual(validate.garrison_errors(self.doc), [])
        self.g["door_radius_m"], self.g["reslot_hold_s"] = 0.5, self.g["reslot_s"]
        self.assertEqual(validate.garrison_errors(self.doc),
                         ["combat_rules.json: garrison.door_radius_m 0.5 must be at least 1.0 (half a cell plus slack)",
                          "combat_rules.json: garrison.reslot_hold_s 5.0 must be below reslot_s 5.0"])


class Dressing(unittest.TestCase):
    """#252: data/maps/greybox_01/dressing.json against its map (map01-dressing.md), exact error lists."""

    W = "maps/greybox_01/dressing.json"

    def setUp(self):
        import map_checks
        self.mc = map_checks
        folder = Path(__file__).resolve().parents[2] / "data" / "maps" / "greybox_01"
        self.map = json.loads((folder / "map.json").read_text(encoding="utf-8"))
        self.d = json.loads((folder / "dressing.json").read_text(encoding="utf-8"))
        errors = []
        self.mult_foot = {r["class"]: r["mult_foot"]
                          for r in validate.load_complete_table("terrain.csv", "terrain.schema.json", "class", errors)[0]}
        self.assertEqual(errors, [])

    def check(self):
        return self.mc.dressing_errors(self.d, "greybox_01", self.map, self.mult_foot)

    def area(self, aid):
        return next(a for a in self.d["areas"] if a["id"] == aid)

    def building(self, bid):
        return next(b for b in self.d["buildings"] if b["id"] == bid)

    def test_repository_dressing_is_clean_and_schema_valid(self):
        from jsonschema import Draft202012Validator
        self.assertEqual(list(Draft202012Validator(validate.load_schema("dressing.schema.json")).iter_errors(self.d)), [])
        self.assertEqual(self.check(), [])

    def test_map_must_match_folder(self):                                  # 2
        self.d["map"] = "greybox_02"
        self.assertEqual(self.check(), [f"{self.W}: map 'greybox_02' is not this folder's map 'greybox_01'"])

    def test_where_ids_must_exist_in_the_map(self):                        # 3
        self.area("woods")["where"]["terrain_ids"].append("wood_x")
        self.area("hedges")["where"]["feature_ids"].append("hedge_x")
        self.area("ridge")["where"]["relief_ids"] = ["ridge_x"]
        self.assertEqual(self.check(), [f"{self.W}: area 'woods': terrain_ids 'wood_x' is not in map.json",
                                        f"{self.W}: area 'hedges': feature_ids 'hedge_x' is not in map.json",
                                        f"{self.W}: area 'ridge': relief_ids 'ridge_x' is not in map.json"])

    def test_assets_and_looks_must_exist(self):                            # 4
        self.area("woods")["items"][1]["asset"] = "tree_palm"
        self.building("farmhouse")["look"] = "castle"
        self.assertEqual(self.check(), [f"{self.W}: area 'woods': asset 'tree_palm' is not in assets",
                                        f"{self.W}: building 'farmhouse': look 'castle' is not in looks"])

    def test_buildings_listed_once_and_only_map_buildings(self):           # 5
        self.d["buildings"] = [b for b in self.d["buildings"] if b["id"] != "farm_shed"]
        self.d["buildings"].append(dict(self.building("farmhouse")))
        self.d["buildings"].append(dict(self.building("farm_barn"), id="wall_farmyard"))
        self.assertEqual(self.check(), [f"{self.W}: building 'farm_shed' has no entry in buildings",
                                        f"{self.W}: building 'farmhouse' is listed more than once",
                                        f"{self.W}: building 'wall_farmyard': not a building feature in map.json"])

    def test_entrances_unique_sides_on_door_cells_of_their_side(self):     # 6
        e = self.building("farmhouse")["entrances"]
        e[1]["side"] = "S"                       # N door relabelled S: two on S, and S is the wrong side
        e[0]["side"], e[2]["side"] = "W", "E"    # east and west labels swapped
        e[3]["cell"] = [93, 200]                 # inside the farmhouse, not a door cell
        self.assertEqual(self.check(), [
            f"{self.W}: building 'farmhouse': two entrances on side S",
            f"{self.W}: building 'farmhouse': W entrance cell (96, 201) is not on the building's W side",
            f"{self.W}: building 'farmhouse': S entrance cell (91, 204) is not on the building's S side",
            f"{self.W}: building 'farmhouse': E entrance cell (87, 201) is not on the building's E side",
            f"{self.W}: building 'farmhouse': S entrance cell (93, 200) is not a door cell"])

    def test_band_must_widen(self):                                        # 7
        self.area("woods")["items"][0]["band_m"] = [6, 6]
        self.assertEqual(self.check(), [f"{self.W}: area 'woods': tree_pine band_m to 6 must exceed from 6"])

    def test_area_ids_are_unique(self):
        self.d["areas"].append(dict(self.area("marsh")))
        self.assertEqual(self.check(), [f"{self.W}: area 'marsh': duplicate id"])


class Vfx(unittest.TestCase):
    """#255: data/vfx.json cross-checks (combat-vfx.md), on a mutated copy of the repository file."""

    def setUp(self):
        self.doc = json.loads((validate.DATA / "vfx.json").read_text(encoding="utf-8"))
        rules = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        factions = json.loads((validate.DATA / "factions.json").read_text(encoding="utf-8"))
        errors = []
        self.weapons = {w["id"] for w in validate.load_rows("weapons.csv", "weapons.schema.json", errors)}
        features = {r["id"] for r in validate.load_rows("features.csv", "features.schema.json", errors)}
        self.assertEqual(errors, [])
        self.surfaces = set(validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"]) | features
        self.he = validate.blast_weapons(rules)  # he.weapons keys, plus breach.weapon once #447 adds it (#446)
        self.optional = validate.optional_blast_weapons(rules)  # the hand grenade (#850, #900)
        self.smoke = set(rules["smoke"]["sources"]) | set(rules["smoke"]["shells"])
        self.factions = {f["id"] for f in factions["factions"]}
        self.weather = set(rules["weather"]["presets"])

    def check(self, he=True, smoke=True, factions=True, weather=True):
        return validate.vfx_errors(self.doc, self.weapons, self.surfaces, self.he if he else None,
                                   self.smoke if smoke else None, self.factions if factions else None,
                                   self.optional, self.weather if weather else None)

    def test_repository_vfx_is_clean_and_schema_valid(self):
        from jsonschema import Draft202012Validator
        self.assertEqual(list(Draft202012Validator(validate.load_schema("vfx.schema.json")).iter_errors(self.doc)), [])
        self.assertEqual(self.check(), [])

    def test_schema_rejects_a_missing_section(self):
        from jsonschema import Draft202012Validator
        del self.doc["camera"]
        self.assertEqual([e.message for e in Draft202012Validator(validate.load_schema("vfx.schema.json"))
                          .iter_errors(self.doc)], ["'camera' is a required property"])

    def test_weapons_missing_and_extra(self):
        del self.doc["weapons"]["hmg_127"]
        self.doc["weapons"]["laser_9000"] = "rifle"
        self.assertEqual(self.check(), ["vfx.json: weapons has no entry for a weapons.csv id 'hmg_127'",
                                        "vfx.json: weapons: 'laser_9000' is not a weapons.csv id"])

    def test_weapon_class_unknown(self):
        self.doc["weapons"]["hmg_127"] = "railgun"
        self.assertEqual(self.check(), ["vfx.json: weapons.hmg_127: 'railgun' is not a weapon_classes key"])

    def test_tracer_every_needs_a_tracer(self):
        self.doc["weapon_classes"]["mg"]["tracer"] = None
        every = self.doc["weapon_classes"]["mg"]["tracer_every"]
        self.assertEqual(self.check(), [f"vfx.json: weapon_classes.mg: tracer_every {every} needs a tracer"])

    def test_no_tracer_is_fine_when_never_drawn(self):
        self.doc["weapon_classes"]["mg"]["tracer_every"] = 0
        self.doc["weapon_classes"]["mg"]["tracer"] = None
        self.assertEqual(self.check(), [])

    def test_surfaces_missing_and_extra(self):
        del self.doc["surfaces"]["marsh"]
        self.doc["surfaces"]["lava"] = self.doc["surfaces"]["open"]
        self.assertEqual(self.check(), [
            "vfx.json: surfaces has no entry for a terrain class or features.csv id 'marsh'",
            "vfx.json: surfaces: 'lava' is not a terrain class or features.csv id"])

    def test_surfaces_need_features_too(self):
        del self.doc["surfaces"]["hulk"]
        self.assertEqual(self.check(), ["vfx.json: surfaces has no entry for a terrain class or features.csv id 'hulk'"])

    def test_blasts_missing_and_extra(self):
        del self.doc["blasts"]["mortar_81"]
        self.doc["blasts"]["hmg_127"] = self.doc["blasts"]["mortar_120"]
        self.assertEqual(self.check(), [
            "vfx.json: blasts has no entry for a combat_rules.json he weapon, breach.weapon or the grenade weapon "
            "'mortar_81'",
            "vfx.json: blasts: 'hmg_127' is not a combat_rules.json he weapon, breach.weapon or the grenade weapon"])
        self.assertEqual(self.check(he=False), [])

    def test_grenade_blast_is_optional(self):                              # 6 (#900)
        self.assertEqual(self.optional, {"frag_grenade"})
        self.doc["blasts"].pop("frag_grenade", None)
        self.assertEqual(self.check(), [])  # absent: the blast draws as the fallback
        self.doc["blasts"]["frag_grenade"] = self.doc["blasts"]["mortar_81"]
        self.assertEqual(self.check(), [])  # present: allowed
        self.optional = set()               # a combat_rules.json without destruction_v2: the row is an extra key
        self.assertEqual(self.check(), [
            "vfx.json: blasts: 'frag_grenade' is not a combat_rules.json he weapon, breach.weapon or the grenade "
            "weapon"])

    def test_optional_blast_weapons_needs_destruction_v2(self):            # 6 (#900)
        rules = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        self.assertEqual(validate.optional_blast_weapons(rules), {rules["destruction_v2"]["grenade"]["weapon"]})
        del rules["destruction_v2"]
        self.assertEqual(validate.optional_blast_weapons(rules), set())

    def test_smoke_missing_and_extra(self):
        del self.doc["smoke"]["discharger"]
        self.doc["smoke"]["howitzer_155"] = self.doc["smoke"]["mortar_120"]
        self.assertEqual(self.check(), [
            "vfx.json: smoke has no entry for a combat_rules.json smoke source or shell 'discharger'",
            "vfx.json: smoke: 'howitzer_155' is not a combat_rules.json smoke source or shell"])
        self.assertEqual(self.check(smoke=False), [])

    def test_tracer_colours_missing_and_extra(self):
        del self.doc["tracer_colours"]["edp"]
        self.doc["tracer_colours"]["xyz"] = "#FF0000"
        self.assertEqual(self.check(), ["vfx.json: tracer_colours has no entry for a faction 'edp'",
                                        "vfx.json: tracer_colours: 'xyz' is not a faction"])
        self.assertEqual(self.check(factions=False), [])

    def test_weather_presets_missing_and_extra(self):                      # 12 (#1118)
        del self.doc["weather"]["presets"]["mist"]
        self.doc["weather"]["presets"]["sandstorm"] = self.doc["weather"]["presets"]["fog"]
        self.assertEqual(self.check(), [
            "vfx.json: weather.presets has no entry for a combat_rules.json weather preset 'mist'",
            "vfx.json: weather.presets: 'sandstorm' is not a combat_rules.json weather preset"])
        self.assertEqual(self.check(weather=False), [])  # combat_rules.json without a weather block, or broken

    def test_weather_block_is_optional(self):                              # 12 (#1118)
        del self.doc["weather"]
        self.assertEqual(self.check(), [])

    def test_main_reports_vfx_errors(self):
        """validate.main() wiring, on a copy of data/: a schema error (root level: no empty path segment),
        then a cross-check error."""
        def run(edit):
            def edit_vfx(data):
                doc = json.loads((data / "vfx.json").read_text(encoding="utf-8"))
                edit(doc)
                (data / "vfx.json").write_text(json.dumps(doc), encoding="utf-8")
            return run_main_on_copy(edit_vfx)

        self.assertEqual(run(lambda doc: doc.pop("budget")),
                         (1, ["Data validation FAILED:", "  - vfx.json: 'budget' is a required property"]))
        self.assertEqual(run(lambda doc: doc["weapons"].pop("agl_40")),
                         (1, ["Data validation FAILED:",
                              "  - vfx.json: weapons has no entry for a weapons.csv id 'agl_40'"]))
        self.assertEqual(run(lambda doc: doc["weather"]["presets"].pop("haze")),  # #1118: the presets are passed
                         (1, ["Data validation FAILED:",
                              "  - vfx.json: weather.presets has no entry for a combat_rules.json weather preset "
                              "'haze'"]))

    def test_camera_bands_ordered(self):
        cam = self.doc["camera"]
        cam["close_max_m"], cam["shake_full_below_m"] = cam["far_min_m"], cam["shake_none_above_m"]
        self.assertEqual(self.check(), [
            f"vfx.json: camera.close_max_m {cam['far_min_m']} must be below far_min_m {cam['far_min_m']}",
            f"vfx.json: camera.shake_full_below_m {cam['shake_none_above_m']} must be below "
            f"shake_none_above_m {cam['shake_none_above_m']}"])

    def test_unseen_streak_not_bolder_than_tracer(self):
        read = self.doc["readability"]
        read["unseen_streak"]["min_width_px"] = read["tracer_min_width_px"]  # equal is allowed
        self.assertEqual(self.check(), [])
        read["unseen_streak"]["min_width_px"] = 4
        self.assertEqual(self.check(), [
            f"vfx.json: readability.unseen_streak.min_width_px 4 must not exceed "
            f"tracer_min_width_px {read['tracer_min_width_px']}"])

    def test_distance_weights_ordered(self):
        weight = self.doc["readability"]["distance"]["weight"]
        weight.update(blast=0.5, secondary=0.5, primary=0.5)  # ties are allowed
        self.assertEqual(self.check(), [])
        for blast, secondary, primary in ((0.6, 0.5, 1.0), (0.3, 1.0, 0.9)):
            with self.subTest(blast=blast, secondary=secondary, primary=primary):
                weight.update(blast=blast, secondary=secondary, primary=primary)
                self.assertEqual(self.check(), [
                    f"vfx.json: readability.distance.weight must be blast <= secondary <= primary, got "
                    f"blast {blast}, secondary {secondary}, primary {primary}"])


class Audio(unittest.TestCase):
    """#352: data/audio.json cross-checks (combat-audio.md, the issue's checks 1-7), on a mutated copy of the
    repository file. One clean case (the repository file) plus a failing case per check."""

    def setUp(self):
        self.doc = json.loads((validate.DATA / "audio.json").read_text(encoding="utf-8"))
        self.vfx = json.loads((validate.DATA / "vfx.json").read_text(encoding="utf-8"))

    def check(self, vfx=True):
        return validate.audio_errors(self.doc, self.vfx if vfx else None)

    def test_repository_audio_is_clean_and_schema_valid(self):
        from jsonschema import Draft202012Validator
        self.assertEqual(list(Draft202012Validator(validate.load_schema("audio.schema.json"))
                              .iter_errors(self.doc)), [])
        self.assertEqual(self.check(), [])

    def test_schema_rejects_a_missing_section(self):
        from jsonschema import Draft202012Validator
        del self.doc["budget"]
        self.assertEqual([e.message for e in Draft202012Validator(validate.load_schema("audio.schema.json"))
                          .iter_errors(self.doc)], ["'budget' is a required property"])

    # 1. keys follow vfx.json
    def test_weapon_classes_follow_vfx(self):
        del self.doc["weapon_classes"]["agl"]
        self.doc["weapon_classes"]["railgun"] = None
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes has no entry for a vfx.json weapon_classes key 'agl'",
            "audio.json: weapon_classes: 'railgun' is not a vfx.json weapon_classes key",
            "audio.json: sets.shot_agl is not used anywhere"])
        self.assertEqual(self.check(vfx=False), ["audio.json: sets.shot_agl is not used anywhere"])

    def test_surfaces_blasts_smoke_follow_vfx(self):
        del self.doc["surfaces"]["hulk"]
        self.doc["surfaces"]["lava"] = "impact_metal"
        del self.doc["blasts"]["agl_40"]
        self.doc["blasts"]["rocket_999"] = self.doc["blasts"]["rocket_122"]
        self.doc["blasts"]["agl_40x"] = {"set": "blast_small", "level_db": 4, "layers_m": [40, 250, 800], "max_m": 2000}
        del self.doc["smoke"]["grenade"]
        self.doc["smoke"]["smoke_pot"] = self.doc["smoke"]["discharger"]
        self.doc["smoke"]["grenade_x"] = {"set": "smoke_pop_hiss", "level_db": -6, "max_m": 200}
        self.assertEqual(self.check(), [
            "audio.json: surfaces has no entry for a vfx.json surfaces key 'hulk'",
            "audio.json: surfaces: 'lava' is not a vfx.json surfaces key",
            "audio.json: blasts has no entry for a vfx.json blasts key 'agl_40'",
            "audio.json: blasts: 'agl_40x' is not a vfx.json blasts key",
            "audio.json: blasts: 'rocket_999' is not a vfx.json blasts key",
            "audio.json: smoke has no entry for a vfx.json smoke key 'grenade'",
            "audio.json: smoke: 'grenade_x' is not a vfx.json smoke key",
            "audio.json: smoke: 'smoke_pot' is not a vfx.json smoke key"])
        self.assertEqual(self.check(vfx=False), [])

    def test_incoming_keys_are_vfx_weapon_classes(self):
        del self.vfx["weapon_classes"]["mlrs"]
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes: 'mlrs' is not a vfx.json weapon_classes key",
            "audio.json: incoming.mlrs: 'mlrs' is not a vfx.json weapon_classes key"])

    # 2. every set named exists, and every set is used
    def test_named_set_missing(self):
        self.doc["weapon_classes"]["rifle"]["crack"]["set"] = "crack_tiny"
        self.doc["vehicles"]["chassis"]["tracked_heavy"]["tracks"] = "tracks_none"
        self.doc["ambience"]["beds"]["water"]["set"] = "amb_sea"
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes.rifle.crack.set: 'crack_tiny' is not a sets key",
            "audio.json: vehicles.chassis.tracked_heavy.tracks: 'tracks_none' is not a sets key",
            "audio.json: ambience.beds.water.set: 'amb_sea' is not a sets key",
            "audio.json: sets.tracks_heavy is not used anywhere",
            "audio.json: sets.amb_water is not used anywhere"])

    def test_every_use_is_found(self):
        """Each kind of use the issue lists, renamed in turn, is reported at its own path."""
        paths = [(("weapon_classes", "rifle", "set"), "weapon_classes.rifle.set"),
                 (("weapon_classes", "rifle", "crack", "set"), "weapon_classes.rifle.crack.set"),
                 (("surfaces", "road"), "surfaces.road"),
                 (("hits", "soft", "set"), "hits.soft.set"),
                 (("blasts", "agl_40", "set"), "blasts.agl_40.set"),
                 (("debris", "set"), "debris.set"),
                 (("smoke", "grenade", "set"), "smoke.grenade.set"),
                 (("incoming", "mortar", "set"), "incoming.mortar.set"),
                 (("vehicles", "chassis", "wheeled_light", "engine"), "vehicles.chassis.wheeled_light.engine"),
                 (("vehicles", "chassis", "tracked_medium", "tracks"), "vehicles.chassis.tracked_medium.tracks"),
                 (("ambience", "wind", "set"), "ambience.wind.set"),
                 (("ambience", "birds", "set"), "ambience.birds.set"),
                 (("ambience", "battle_bed", "set"), "ambience.battle_bed.set"),
                 (("ambience", "beds", "forest", "set"), "ambience.beds.forest.set")]
        original = copy.deepcopy(self.doc)
        for keys, where in paths:
            self.doc = copy.deepcopy(original)
            node = self.doc
            for k in keys[:-1]:
                node = node[k]
            node[keys[-1]] = "no_such_set"
            self.assertIn(f"audio.json: {where}: 'no_such_set' is not a sets key", self.check(), where)

    def test_orphan_set(self):
        self.doc["sets"]["shot_laser"] = dict(self.doc["sets"]["shot_rifle"])
        self.assertEqual(self.check(), ["audio.json: sets.shot_laser is not used anywhere"])

    def test_silent_class_and_wheeled_chassis_name_no_set(self):
        self.assertIsNone(self.doc["weapon_classes"]["none"])
        self.assertIsNone(self.doc["vehicles"]["chassis"]["wheeled_light"]["tracks"])
        self.assertNotIn(None, [name for _, name, _ in validate.audio_set_uses(self.doc)])

    # 3. set shape matches its use
    def test_layered_and_loop(self):
        sets = self.doc["sets"]
        sets["shot_mg"]["layered"] = False
        sets["blast_small"]["loop"] = True
        sets["crack_small"]["layered"] = True
        sets["amb_wind"]["loop"] = False
        sets["hit_soft"]["layered"] = True
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes.rifle.crack.set: set 'crack_small' must have layered false",
            "audio.json: weapon_classes.mg.set: set 'shot_mg' must have layered true",
            "audio.json: weapon_classes.mg.crack.set: set 'crack_small' must have layered false",
            "audio.json: hits.soft.set: set 'hit_soft' must have layered false",
            "audio.json: blasts.agl_40.set: set 'blast_small' must have loop false",
            "audio.json: blasts.frag_grenade.set: set 'blast_small' must have loop false",
            "audio.json: ambience.wind.set: set 'amb_wind' must have loop true"])

    def test_categories(self):
        sets = self.doc["sets"]
        sets["shot_rifle"]["category"] = "blasts"
        sets["impact_water"]["category"] = "cracks"
        sets["blast_debris"]["category"] = "impacts"
        sets["incoming_mortar"]["category"] = "blasts"
        sets["engine_wheeled_light"]["category"] = "ambience"
        sets["amb_wind"]["category"] = "ambience"
        sets["amb_battle_bed"]["category"] = "ambience"
        sets["amb_forest"]["category"] = "wind"
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes.rifle.set: set 'shot_rifle' category 'blasts' must be 'launches' or 'shots'",
            "audio.json: surfaces.water: set 'impact_water' category 'cracks' must be 'impacts'",
            "audio.json: debris.set: set 'blast_debris' category 'impacts' must be 'blasts'",
            "audio.json: incoming.mortar.set: set 'incoming_mortar' category 'blasts' must be 'incoming'",
            "audio.json: vehicles.chassis.wheeled_light.engine: set 'engine_wheeled_light' category 'ambience' "
            "must be 'vehicles'",
            "audio.json: ambience.wind.set: set 'amb_wind' category 'ambience' must be 'wind'",
            "audio.json: ambience.battle_bed.set: set 'amb_battle_bed' category 'ambience' must be 'battle_bed'",
            "audio.json: ambience.beds.forest.set: set 'amb_forest' category 'wind' must be 'ambience'"])

    def test_hit_and_smoke_categories_are_free(self):
        """The issue names no category for hits and smoke (the data has impacts, blasts and launches there)."""
        self.doc["sets"]["hit_soft"]["category"] = "vehicles"
        self.doc["sets"]["smoke_shell"]["category"] = "wind"
        self.assertEqual(self.check(), [])

    # 4. rising distances
    def test_layers_rise_to_max(self):
        self.doc["weapon_classes"]["rifle"]["layers_m"] = [50, 50, 1000]   # equal: not rising
        self.doc["weapon_classes"]["mg"]["max_m"] = 1000                   # max_m equal to the last layer
        self.doc["blasts"]["agl_40"]["layers_m"] = [250, 40, 800]
        self.assertEqual(self.check(), [
            "audio.json: weapon_classes.rifle: layers_m [50, 50, 1000] and max_m 2500 must rise",
            "audio.json: weapon_classes.mg: layers_m [50, 300, 1000] and max_m 1000 must rise",
            "audio.json: blasts.agl_40: layers_m [250, 40, 800] and max_m 2000 must rise"])

    def test_mix_anchors_rise(self):
        self.doc["mix"]["anchors_m"] = [12, 1500, 1500]
        self.assertEqual(self.check(), ["audio.json: mix.anchors_m [12, 1500, 1500] must rise"])

    # 5. vehicles
    def test_by_class_names_a_chassis(self):
        self.doc["vehicles"]["by_class"]["mbt"]["wheeled"] = "hover_heavy"
        self.assertEqual(self.check(), [
            "audio.json: vehicles.by_class.mbt.wheeled: 'hover_heavy' is not a vehicles.chassis key"])

    def test_full_pitch_not_below_idle(self):
        c = self.doc["vehicles"]["chassis"]["tracked_heavy"]
        c["full_pitch"] = c["idle_pitch"]  # equal is allowed (>=)
        self.assertEqual(self.check(), [])
        c["full_pitch"] = 0.8
        self.assertEqual(self.check(), ["audio.json: vehicles.chassis.tracked_heavy: full_pitch 0.8 is below "
                                        "idle_pitch 0.85"])

    # 6. ambience beds
    def test_bed_surfaces_are_vfx_surfaces(self):
        self.doc["ambience"]["beds"]["water"]["surfaces"].append("lava")
        self.assertEqual(self.check(), [
            "audio.json: ambience.beds.water.surfaces: 'lava' is not a vfx.json surfaces key"])
        self.assertEqual(self.check(vfx=False), [])

    def test_surface_in_one_bed_only(self):
        self.doc["ambience"]["beds"]["forest"]["surfaces"].append("road")
        self.assertEqual(self.check(vfx=False), [
            "audio.json: ambience.beds.forest.surfaces: 'road' is already in bed 'open'"])

    # 7. voice budget
    def test_voice_budget(self):
        voices = self.doc["budget"]["voices"]
        self.doc["budget"]["real_voices"] = sum(voices.values())  # equal is allowed
        self.assertEqual(self.check(), [])
        voices["shots"] += 1
        total = sum(voices.values())
        self.assertEqual(self.check(), [f"audio.json: budget.voices add up to {total}, above real_voices {total - 1}"])

    def test_main_reports_audio_errors(self):
        """validate.main() wiring, on a copy of data/: a schema error, then a cross-check error, then a
        vfx.json schema error that skips the checks against vfx.json but not the others."""
        def run(audio_edit, vfx_edit=None):
            def edit(data):
                for name, fn in (("audio.json", audio_edit), ("vfx.json", vfx_edit)):
                    if fn is not None:
                        doc = json.loads((data / name).read_text(encoding="utf-8"))
                        fn(doc)
                        (data / name).write_text(json.dumps(doc), encoding="utf-8")
            return run_main_on_copy(edit)

        self.assertEqual(run(lambda doc: doc.pop("mix")),
                         (1, ["Data validation FAILED:", "  - audio.json: 'mix' is a required property"]))
        self.assertEqual(run(lambda doc: doc["surfaces"].pop("field")),
                         (1, ["Data validation FAILED:",
                              "  - audio.json: surfaces has no entry for a vfx.json surfaces key 'field'"]))

        def bad_audio(doc):
            doc["surfaces"].pop("field")
            doc["mix"]["anchors_m"] = [90, 12, 1500]
        self.assertEqual(run(bad_audio, lambda doc: doc.pop("camera")),
                         (1, ["Data validation FAILED:", "  - vfx.json: 'camera' is a required property",
                              "  - audio.json: mix.anchors_m [90, 12, 1500] must rise"]))


class AudioSources(unittest.TestCase):
    """#352: data/audio_sources.json cross-checks (combat-audio.md section 12; the issue's check 8)."""

    def setUp(self):
        self.doc = json.loads((validate.DATA / "audio_sources.json").read_text(encoding="utf-8"))
        audio = json.loads((validate.DATA / "audio.json").read_text(encoding="utf-8"))
        self.sets = set(audio["sets"])

    def check(self, sets=True):
        return validate.audio_sources_errors(self.doc, self.sets if sets else None)

    def test_repository_sources_are_clean_and_schema_valid(self):
        from jsonschema import Draft202012Validator
        self.assertEqual(list(Draft202012Validator(validate.load_schema("audio_sources.schema.json"))
                              .iter_errors(self.doc)), [])
        self.assertEqual(self.check(), [])

    def test_schema_rejects_an_unknown_licence(self):
        from jsonschema import Draft202012Validator
        self.doc["files"][0]["licence"] = "CC-BY-4.0"
        self.assertIn("'CC-BY-4.0' is not one of ['CC0-1.0', 'sonniss-gdc', 'own']",
                      [e.message for e in Draft202012Validator(validate.load_schema("audio_sources.schema.json"))
                       .iter_errors(self.doc)])

    def schema_errors(self):
        from jsonschema import Draft202012Validator
        return list(Draft202012Validator(validate.load_schema("audio_sources.schema.json")).iter_errors(self.doc))

    def imported(self):
        """Index of a freesound entry that is imported (CC0, so the script rule does not apply)."""
        return next(i for i, f in enumerate(self.doc["files"])
                    if f["status"] == "imported" and f["source"] == "freesound")

    def test_schema_content_path_rules(self):
        """#801/#803: an imported file names where it went; a list names two or more distinct /Game/Audio/ folders.
        Each case starts from the clean repository document and must fail on its own rule: exactly one error, at
        that entry's content_path, from the keyword named (a list case fails the array branch of the oneOf)."""
        i = self.imported()
        self.assertEqual(self.schema_errors(), [])
        clean = copy.deepcopy(self.doc)
        cases = {
            "imported with a null path": (None, "not"),
            "a one-item list": (["/Game/Audio/shot_rifle/close/single"], "minItems"),
            "a list item outside /Game/Audio/": (["/Game/Audio/shot_rifle/close/single", "/Game/Bench/x"], "pattern"),
            "duplicate list items": (["/Game/Audio/shot_rifle/close/single"] * 2, "uniqueItems"),
        }
        for name, (path, keyword) in cases.items():
            with self.subTest(name):
                self.doc = copy.deepcopy(clean)
                self.doc["files"][i]["content_path"] = path
                errors = self.schema_errors()
                self.assertEqual([list(e.absolute_path) for e in errors], [["files", i, "content_path"]])
                found = [errors[0].validator] + [c.validator for c in errors[0].context]
                self.assertIn(keyword, found)
        with self.subTest("a candidate may have a null path"):
            self.doc = copy.deepcopy(clean)
            self.doc["files"][i]["status"] = "candidate"
            self.doc["files"][i]["content_path"] = None
            self.assertEqual(self.schema_errors(), [])

    def test_schema_script_source_is_own_licence(self):
        """#801/#803: a file a repo script made is our own work, never CC0."""
        i = next(i for i, f in enumerate(self.doc["files"]) if f["source"] == "script")
        self.assertEqual(self.schema_errors(), [])
        self.doc["files"][i]["licence"] = "CC0-1.0"
        self.assertEqual([(list(e.absolute_path), e.validator) for e in self.schema_errors()],
                         [(["files", i, "licence"], "const")])

    def test_file_set_is_an_audio_set(self):
        self.doc["files"][1]["set"] = "shot_laser"
        self.assertEqual(self.check(), ["audio_sources.json: files/1: set 'shot_laser' is not an audio.json sets key"])
        self.assertEqual(self.check(sets=False), [])

    def test_file_licence_is_listed(self):
        """The schema allows three licence ids; the file must also describe the one each entry uses."""
        del self.doc["licences"]["own"]
        own = [i for i, f in enumerate(self.doc["files"]) if f["licence"] == "own"]
        self.assertTrue(own)
        self.assertEqual(self.check(), [f"audio_sources.json: files/{i}: licence 'own' is not a licences key"
                                        for i in own])

    def test_url_appears_once(self):
        url = self.doc["files"][0]["url"]
        self.doc["files"][3]["url"] = url
        self.assertEqual(self.check(), [f"audio_sources.json: files/3: url {url} is already files/0"])

    def test_null_urls_are_not_duplicates(self):
        self.assertGreaterEqual(sum(f["url"] is None for f in self.doc["files"]), 2)
        self.assertEqual(self.check(), [])

    def test_main_reports_source_errors(self):
        """validate.main() wiring: a cross-check error; and with audio.json schema-broken, the set check is
        skipped but the licence and URL checks still run."""
        def run(sources_edit, audio_edit=None):
            def edit(data):
                for name, fn in (("audio_sources.json", sources_edit), ("audio.json", audio_edit)):
                    if fn is not None:
                        doc = json.loads((data / name).read_text(encoding="utf-8"))
                        fn(doc)
                        (data / name).write_text(json.dumps(doc), encoding="utf-8")
            return run_main_on_copy(edit)

        def bad_set(doc):
            doc["files"][0]["set"] = "shot_laser"
        self.assertEqual(run(bad_set), (1, ["Data validation FAILED:",
                                            "  - audio_sources.json: files/0: set 'shot_laser' is not an audio.json "
                                            "sets key"]))

        def bad_set_and_url(doc):
            bad_set(doc)
            doc["files"][2]["url"] = doc["files"][0]["url"]
        url = self.doc["files"][0]["url"]
        self.assertEqual(run(bad_set_and_url, lambda doc: doc.pop("sets")),
                         (1, ["Data validation FAILED:", "  - audio.json: 'sets' is a required property",
                              f"  - audio_sources.json: files/2: url {url} is already files/0"]))


class LoadJson(unittest.TestCase):
    """A missing or malformed data file is reported, not a crash (#88 review)."""

    def load(self, text):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(validate, "DATA", Path(d)):
                path = Path(d) / "x.json"
                if text is not None:
                    path.write_text(text, encoding="utf-8")
                errors = []
                return validate.load_json(path, errors), errors

    def test_missing_file_is_an_error(self):
        doc, errors = self.load(None)
        self.assertIsNone(doc)
        self.assertTrue(errors[0].startswith("x.json: cannot read"))

    def test_bad_syntax_names_the_line(self):
        doc, errors = self.load('{\n  "a": 1,\n}')
        self.assertIsNone(doc)
        self.assertTrue(errors[0].startswith("x.json: invalid JSON at line "))

    def test_top_level_must_be_an_object(self):
        self.assertEqual(self.load("[1, 2]")[1], ["x.json: top level must be an object"])

    def test_non_utf8_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.json"
            path.write_bytes(b'{"a": "\xff"}')
            errors = []
            self.assertIsNone(validate.load_json(path, errors))
            self.assertEqual(errors, ["x.json: not UTF-8 text"])

    def test_good_file_loads(self):
        self.assertEqual(self.load('{"a": 1}'), ({"a": 1}, []))


class MapChecks(unittest.TestCase):
    """#92: map and scenario cross-checks, on mutated copies of data/maps/greybox_01."""

    def setUp(self):
        import copy
        import json
        import map_checks
        self.mc = map_checks
        folder = Path(__file__).resolve().parents[2] / "data" / "maps" / "greybox_01"
        self.map = copy.deepcopy(json.loads((folder / "map.json").read_text(encoding="utf-8")))
        self.scn = copy.deepcopy(json.loads((folder / "scenario_demo.json").read_text(encoding="utf-8")))
        self.factions = {"adc", "edp"}
        self.units = {"adc_rifle_squad": "adc", "adc_mg_team": "adc", "adc_at_team": "adc", "adc_mbt": "adc",
                      "edp_rifle_squad": "edp", "edp_mg_team": "edp", "edp_at_team": "edp", "edp_mbt": "edp"}

    def map_errors(self):
        return self.mc.map_errors(self.map, "greybox_01")

    def scenario_errors(self):
        return self.mc.scenario_errors(self.scn, "demo", "greybox_01", self.map, self.factions, self.units)

    def feature(self, fid):
        return next(f for f in self.map["features"] if f["id"] == fid)

    def test_repository_map_and_scenario_are_clean(self):
        self.assertEqual(self.map_errors(), [])
        self.assertEqual(self.scenario_errors(), [])

    def test_face_inside_map_and_away_from_at_is_clean(self):
        # vehicles.md §10.7 (#382): `face` is optional; a valid one adds no error.
        self.scn["forces"][0]["face"] = [512, 512]
        self.assertEqual(self.scenario_errors(), [])

    def test_face_outside_map_fails(self):
        f = self.scn["forces"][0]
        f["face"] = [512, 1024]
        self.assertEqual(self.scenario_errors(),
                         [f"maps/greybox_01/scenario_demo.json: force 0 ({f['unit']}): face (512, 1024) is outside the map"])

    def test_face_of_wrong_shape_fails_without_crashing(self):
        f = self.scn["forces"][0]
        for bad in ([512], [512, "north"], "east", [True, 512]):
            f["face"] = bad
            self.assertEqual(self.scenario_errors(),
                             [f"maps/greybox_01/scenario_demo.json: force 0 ({f['unit']}): face must be [x, y] in metres"])

    def test_face_equal_to_at_fails(self):
        f = self.scn["forces"][0]
        f["face"] = list(f["at"])
        self.assertEqual(self.scenario_errors(),
                         [f"maps/greybox_01/scenario_demo.json: force 0 ({f['unit']}): face equals at, so it gives no heading"])

    def test_point_outside_map_fails(self):
        self.feature("hedge_s_west")["line"][0] = [1024, 300]
        self.assertIn("maps/greybox_01/map.json: features 'hedge_s_west': point (1024, 300) is outside 0..1024",
                      self.map_errors())

    def test_building_on_road_fails(self):
        # Straddles main_road between path_house_4 (y 471) and path_house_2 (y 491), clear of both by more than
        # their 2 m reach, so main_road is the only track or road it can meet.
        self.feature("village_house_4")["polygon"] = [[506, 474], [524, 474], [524, 486], [506, 486]]
        self.assertIn("maps/greybox_01/map.json: building 'village_house_4' sits on 'main_road'",
                      self.map_errors())

    def test_building_beside_a_diagonal_track_is_fine(self):
        # village_house_2 is ~9 m from track_farm's diagonal: a bounding-box check would flag it.
        self.assertNotIn("track_farm", " ".join(self.map_errors()))

    def test_duplicate_id_and_folder_mismatch_fail(self):
        self.feature("farm_shed")["id"] = "farmhouse"
        self.map["id"] = "other"
        errs = self.map_errors()
        self.assertIn("maps/greybox_01/map.json: duplicate id 'farmhouse'", errs)
        self.assertIn("maps/greybox_01/map.json: id 'other' does not match its folder", errs)

    def test_zero_area_and_bow_tie_polygons_fail(self):
        self.feature("farm_shed")["polygon"] = [[176, 360], [192, 360], [184, 360]]
        self.feature("farmhouse")["polygon"] = [[176, 396], [196, 410], [196, 396], [176, 404]]  # asymmetric: nonzero area
        errs = self.map_errors()
        self.assertIn("maps/greybox_01/map.json: features 'farm_shed': polygon has zero area", errs)
        self.assertIn("maps/greybox_01/map.json: features 'farmhouse': polygon intersects itself", errs)

    def test_unit_of_the_other_faction_fails(self):
        self.scn["forces"][6]["unit"] = "edp_mbt"  # player 0 is adc
        self.assertIn("maps/greybox_01/scenario_demo.json: force 6 (edp_mbt): unit is not from faction 'adc'",
                      self.scenario_errors())

    def test_force_outside_start_zone_fails(self):
        self.scn["forces"][0]["at"] = [200, 500]
        self.assertIn("maps/greybox_01/scenario_demo.json: force 0 (adc_rifle_squad): (200, 500) is outside "
                      "player 0's start zone", self.scenario_errors())

    # Victory block, scenarios.md §10 (#132). Each test asserts the exact error list.
    W = "maps/greybox_01/scenario_demo.json"

    def point(self, pid):
        return next(p for p in self.scn["victory"]["points"] if p["id"] == pid)

    def test_victory_needs_two_sides_with_forces(self):
        self.scn["sides"].append({"player": 2, "faction": "adc", "start_zone": [[0, 0], [10, 0], [10, 10]]})
        self.assertEqual(self.scenario_errors(),
                         [f"{self.W}: victory needs exactly two sides, found 3",
                          f"{self.W}: victory: player 2 has no forces (annihilated on tick 0)"])

    def test_side_without_forces_fails(self):
        self.scn["forces"] = [f for f in self.scn["forces"] if f["player"] != 1]
        self.assertEqual(self.scenario_errors(), [f"{self.W}: victory: player 1 has no forces (annihilated on tick 0)"])

    def test_duplicate_point_id_fails(self):
        self.point("village")["id"] = "farm"
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'farm': duplicate id"])

    def test_circle_must_stay_inside_the_map(self):
        self.point("farm")["at"] = [30, 385]  # touches x = 0: allowed (radius_m <= x)
        self.assertEqual(self.scenario_errors(), [])
        self.point("farm")["at"] = [29, 385]
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'farm': circle of radius 30 at (29, 385) leaves the map"])
        self.point("farm")["at"] = [994, 385]  # 994 + 30 = size_m: out (x + radius_m < size_m)
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'farm': circle of radius 30 at (994, 385) leaves the map"])

    def test_owner_must_be_a_side(self):
        self.point("village")["owner"] = 5
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'village': owner 5 is not a side's player"])

    def test_centre_in_building_fails(self):
        self.point("farm")["at"] = [186, 400]  # farmhouse spans (176..196, 396..410)
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'farm': centre is inside building 'farmhouse'"])

    def test_centre_on_water_cell_fails(self):
        self.point("farm")["at"] = [149, 308]  # cell centre (149, 309): inside farm_pond (130..150, 300..316)
        self.assertEqual(self.scenario_errors(), [f"{self.W}: point 'farm': centre is on water 'farm_pond'"])
        self.point("farm")["at"] = [150, 308]  # cell centre (151, 309): east of the pond's half-open edge
        self.assertEqual(self.scenario_errors(), [])

    def test_touching_circles_overlap(self):
        self.point("village")["at"] = [266, 385]  # 60 m from the farm = r1 + r2: must be strictly more
        self.assertEqual(self.scenario_errors(), [f"{self.W}: points 'farm' and 'village' overlap"])

    def test_rule_p_half_open_edges(self):
        square = [(0, 0), (4, 0), (4, 4), (0, 4)]
        self.assertTrue(self.mc.inside((0, 0), square))   # west/south edges are in
        self.assertFalse(self.mc.inside((4, 2), square))  # east edge is out
        self.assertFalse(self.mc.inside((2, 4), square))  # north edge is out


class Crossing(unittest.TestCase):
    """#1254: crossing.md §10 checks, on mutated copies of data/maps/greybox_01/scenario_crossing.json."""

    def setUp(self):
        import copy
        import json
        import map_checks
        self.mc = map_checks
        folder = Path(__file__).resolve().parents[2] / "data" / "maps" / "greybox_01"
        self.map = json.loads((folder / "map.json").read_text(encoding="utf-8"))
        self.scn = copy.deepcopy(json.loads((folder / "scenario_crossing.json").read_text(encoding="utf-8")))
        # The four units.csv rows the scenario uses (class, mobility, size as on main), plus one EDP squad.
        self.units = {
            "adc_rifle_squad": {"class": "infantry", "mobility": "foot", "size": 9},
            "adc_at_team": {"class": "infantry", "mobility": "foot", "size": 3},
            "adc_apc": {"class": "apc", "mobility": "wheeled", "size": 1},
            "edp_mbt": {"class": "mbt", "mobility": "tracked", "size": 1},
            "edp_rifle_squad": {"class": "infantry", "mobility": "foot", "size": 9},
        }

    def errors(self):
        return self.mc.crossing_errors(self.scn, "crossing", "greybox_01", self.map, self.units)

    def assertOneError(self, fragment):
        errs = self.errors()
        self.assertEqual(len(errs), 1, errs)
        self.assertIn(fragment, errs[0])

    def test_repository_scenario_is_clean(self):
        self.assertEqual(self.errors(), [])

    def test_side_not_a_player(self):                                   # 1
        self.scn["crossing"]["side"] = 5
        errs = self.errors()
        self.assertTrue(any("side 5 is not a sides player" in e for e in errs), errs)

    def test_vehicle_index_out_of_range(self):                          # 2
        self.scn["crossing"]["vehicles"] = [9]
        self.assertOneError("is not a force index")

    def test_vehicle_negative_index(self):                              # 2 (schema says minimum 0)
        self.scn["crossing"]["vehicles"] = [-1]  # would read the EDP tank from the end of forces
        self.assertOneError("vehicles entry -1 is not a force index")

    def test_vehicle_listed_twice(self):                                # 2 (schema says uniqueItems)
        self.scn["crossing"]["vehicles"] = [3, 3]
        self.assertOneError("vehicles entry 3 is listed twice")

    def test_vehicle_of_other_player(self):                             # 2
        self.scn["crossing"]["vehicles"] = [4]  # the EDP tank
        self.assertOneError("is player 1's, not side 0's")

    def test_vehicle_on_foot(self):                                     # 2
        self.scn["crossing"]["vehicles"] = [2]  # the AT team
        self.assertOneError("has mobility 'foot'")

    def test_wounded_count_differs_from_deadlines(self):                # 3
        self.scn["crossing"]["deadlines_s"] = [120, 360, 360]
        self.assertOneError("have 4 wounded but deadlines_s lists 3")

    def test_wounded_on_other_player(self):                             # 3
        self.scn["forces"].append({"player": 1, "unit": "edp_rifle_squad", "at": [900, 700], "wounded": 1})
        self.assertOneError("wounded on player 1, not the crossing side 0")

    def test_wounded_needed_above_listed(self):                         # 4
        self.scn["crossing"]["wounded_needed"] = 5
        self.assertOneError("wounded_needed 5 is more than the 4 listed wounded")

    def test_exit_zone_point_outside_map(self):                         # 5
        self.scn["crossing"]["exit_zone"][1] = [self.map["size_m"], 440]
        self.assertOneError("is outside the map")

    def test_exit_zone_point_y_outside_map(self):                       # 5
        self.scn["crossing"]["exit_zone"][2] = [580, self.map["size_m"]]
        self.assertOneError("is outside the map")

    def test_exit_zone_point_below_zero(self):                          # 5
        self.scn["crossing"]["exit_zone"][0] = [-1, 440]
        self.assertOneError("exit_zone point (-1, 440) is outside the map")

    def test_exit_zone_on_lower_edge_is_clean(self):                    # 5: 0 is inside, size_m is not
        self.scn["crossing"]["exit_zone"][0] = [0, 0]
        self.assertEqual(self.errors(), [])

    def test_vehicle_starts_in_exit_zone(self):                         # 5
        self.scn["forces"][3]["at"] = [500, 500]
        self.assertOneError("starts inside the exit zone")

    def test_wounded_on_vehicle_class(self):                            # 6
        del self.scn["forces"][0]["wounded"]
        self.scn["forces"][3]["wounded"] = 1
        self.scn["crossing"]["deadlines_s"] = [120]
        self.scn["crossing"]["wounded_needed"] = 1
        errs = self.errors()  # a size-1 APC also fails the size check; this test is about the class
        self.assertTrue(any("wounded on class 'apc'" in e for e in errs), errs)

    def test_wounded_not_below_size(self):                              # 6
        del self.scn["forces"][0]["wounded"]
        self.scn["forces"][2]["wounded"] = 3  # AT team of 3: no fit leader left
        self.scn["crossing"]["deadlines_s"] = [120, 360, 360]
        self.assertOneError("wounded 3 is not below the unit's size 3")

    def test_unit_size_not_an_integer(self):                            # 6
        for bad in (None, "9", True):
            with self.subTest(size=bad):
                self.units["adc_rifle_squad"]["size"] = bad
                self.assertOneError("is not an integer, so wounded 4 can't be checked")

    def test_wounded_without_crossing(self):
        del self.scn["crossing"]
        self.assertOneError("wounded without a crossing block")

    def test_no_crossing_no_wounded_is_clean(self):
        del self.scn["crossing"]
        del self.scn["forces"][0]["wounded"]
        self.assertEqual(self.errors(), [])


class Georeference(unittest.TestCase):
    """#303: map.json `geo` checks the schema cannot make (maps.md "Georeference"). Fixture map dicts, plus the
    committed map 01 and one validate.main() run. Needs pyproj (pinned in .github/workflows/data.yml)."""

    WHERE = "maps/real_test/map.json: geo"

    def setUp(self):
        import map_checks
        from pyproj import Proj, Transformer
        self.mc = map_checks
        # The issue's fixture: a 4,096 m EPSG:2180 cut whose centre is (570677, 461829).
        lon_c, lat_c = Transformer.from_crs("EPSG:2180", "EPSG:4326", always_xy=True).transform(570677, 461829)
        self.north = round(Proj("EPSG:2180").get_factors(lon_c, lat_c).meridian_convergence, 4)
        self.map = {"size_m": 4096, "geo": {
            "nominal": False, "origin_lat": 51.9999985, "origin_lon": 19.9999985, "north_deg": self.north,
            "crs": "EPSG:2180", "origin_en": [568629, 459781], "source": "test fixture"}}

    def errors(self, m=None):
        return self.mc.geo_errors(m or self.map, "real_test")

    def nominal(self, **geo):
        return {"size_m": 1024, "geo": {"nominal": True, "origin_lat": 52.0, "origin_lon": 20.0, "north_deg": 0,
                                        "source": "test fixture", **geo}}

    def test_real_map_passes(self):  # T1
        self.assertTrue(0.81 <= self.north <= 0.82, self.north)
        self.assertEqual(self.errors(), [])

    def test_origin_off_origin_en_fails(self):  # T2: about 11 m north
        self.map["geo"]["origin_lat"] = 52.0001
        self.assertEqual(self.errors(), [
            f"{self.WHERE}: origin_lat/lon (52.0001, 19.9999985) differ from origin_en through EPSG:2180 "
            f"(51.9999985, 19.9999985) by more than 1e-06 degrees"])

    def test_north_not_convergence_fails(self):  # T3
        self.map["geo"]["north_deg"] = 0
        self.assertEqual(self.errors(), [
            f"{self.WHERE}.north_deg: 0 differs from the meridian convergence at the map centre "
            f"({self.north:.4f}) by more than 0.001 degrees"])

    def test_geographic_crs_fails(self):  # T4: degrees, not a projection
        self.map["geo"]["crs"] = "EPSG:4326"
        self.assertEqual(self.errors(), [
            f"{self.WHERE}.crs: EPSG:4326 is not a projected CRS with east and north axes in metres"])

    def test_metre_factor_is_exact(self):  # #374: geo_errors compares unit_conversion_factor to 1.0 exactly
        from pyproj import CRS
        for code in ("EPSG:2180", "EPSG:32634", "EPSG:27700", "EPSG:3857"):
            with self.subTest(code=code):
                self.assertEqual([a.unit_conversion_factor for a in CRS(code).axis_info], [1.0, 1.0])

    def test_feet_crs_fails(self):  # projected, but in US survey feet
        self.map["geo"]["crs"] = "EPSG:2263"
        self.assertEqual(self.errors(), [
            f"{self.WHERE}.crs: EPSG:2263 is not a projected CRS with east and north axes in metres"])

    def test_proj_failure_is_reported_not_raised(self):
        from pyproj.exceptions import ProjError
        with mock.patch("pyproj.Transformer.transform", side_effect=ProjError("boom")) as transform:
            errors = self.errors()
        transform.assert_called_once()  # the patch reached the Transformer from_crs returned
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith(f"{self.WHERE}: PROJ could not transform origin_en through EPSG:2180: "),
                        errors[0])

    def test_max_decimals_pass(self):  # exactly 7 / 7 / 4 decimals are legal
        self.assertEqual(self.errors(self.nominal(origin_lat=52.1234567, origin_lon=20.7654321, north_deg=1.2345)), [])

    def test_unknown_crs_fails(self):
        self.map["geo"]["crs"] = "EPSG:99999"
        self.assertEqual(self.errors(), [f"{self.WHERE}.crs: 'EPSG:99999' is not a CRS pyproj knows"])

    def test_nominal_lat_decimals_fail(self):  # T5
        self.assertEqual(self.errors(self.nominal(origin_lat=52.00000001)),
                         [f"{self.WHERE}.origin_lat: 52.00000001 has more than 7 decimals"])

    def test_lon_and_north_decimals_fail(self):
        self.assertEqual(self.errors(self.nominal(origin_lon=20.00000001, north_deg=1.00001)),
                         [f"{self.WHERE}.origin_lon: 20.00000001 has more than 7 decimals",
                          f"{self.WHERE}.north_deg: 1.00001 has more than 4 decimals"])

    def test_nominal_map_needs_no_pyproj(self):
        with mock.patch.dict(sys.modules, {"pyproj": None}):
            self.assertEqual(self.errors(self.nominal()), [])

    def test_real_map_without_pyproj_fails(self):  # never a silent pass
        with mock.patch.dict(sys.modules, {"pyproj": None}):
            self.assertEqual(self.errors(),
                             [f"{self.WHERE}: a real map needs pyproj to check its crs (pyproj==3.8.0)"])

    def test_ci_installs_the_pinned_pyproj(self):  # the pin lives in two places; keep them equal
        workflow = (validate.ROOT / ".github" / "workflows" / "data.yml").read_text(encoding="utf-8")
        self.assertIn(self.mc.PYPROJ_PIN, workflow)

    def test_map_without_geo_passes(self):
        self.assertEqual(self.errors({"size_m": 1024}), [])

    def test_committed_map01_passes(self):  # T6
        m = json.loads((validate.DATA / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8"))
        self.assertEqual((m["geo"]["nominal"], m["geo"]["origin_lat"], m["geo"]["origin_lon"], m["geo"]["north_deg"]),
                         (True, 52.0, 20.0, 0))
        self.assertEqual(self.mc.geo_errors(m, "greybox_01"), [])

    def test_validate_main_reports_geo_errors(self):
        def edit(data):
            path = data / "maps" / "greybox_01" / "map.json"
            m = json.loads(path.read_text(encoding="utf-8"))
            m["geo"]["origin_lat"] = 52.000000001
            path.write_text(json.dumps(m), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["Data validation FAILED:",
                                 "  - maps/greybox_01/map.json: geo.origin_lat: 52.000000001 has more than 7 decimals"])


class Formations(unittest.TestCase):
    """data/formations.csv is checked against its schema, one row per shape (#102)."""

    # Header and rows come from the shipped data, so a new column (#417) needs no fixture edit; the tests
    # below only edit cells, add or drop rows, and assert the errors that causes (#440).
    _LINES = (validate.DATA / "formations.csv").read_text(encoding="utf-8").splitlines()
    HEADER = _LINES[0]
    ROWS = {line.split(",", 1)[0]: line for line in _LINES[1:] if line.strip()}

    def check(self, lines, header=HEADER):
        """Errors for a formations.csv made of `lines`, as validate.main() would report them."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "schema").mkdir()
            schema = validate.DATA / "schema" / "formations.schema.json"
            (Path(d) / "schema" / schema.name).write_text(schema.read_text(encoding="utf-8"), encoding="utf-8")
            (Path(d) / "formations.csv").write_text("\n".join([header, *lines]) + "\n", encoding="utf-8")
            with mock.patch.object(validate, "DATA", Path(d)):
                errors = []
                validate.load_complete_table("formations.csv", "formations.schema.json", "id", errors)
                return errors

    def edited(self, shape, column, value):
        names = self.HEADER.split(",")
        cells = self.ROWS[shape].split(",")
        cells[names.index(column)] = value
        return [",".join(cells) if k == shape else r for k, r in self.ROWS.items()]

    # Each failure case asserts the exact error list, so a test cannot pass on an unrelated error.

    def test_fixture_rows_are_clean(self):
        self.assertEqual(self.check(self.ROWS.values()), [])

    def test_missing_shape_fails(self):
        self.assertEqual(self.check([self.ROWS["line"], self.ROWS["wedge"]]),
                         ["formations.csv: no row for id 'column'"])

    def test_duplicate_shape_fails(self):
        self.assertEqual(self.check([*self.ROWS.values(), self.ROWS["wedge"]]),
                         ["formations.csv: duplicate id 'wedge'"])

    def test_line_with_depth_fails(self):
        self.assertEqual(self.check(self.edited("line", "back_spacing_m", "2")),
                         ["formations.csv:2: back_spacing_m: 0 was expected"])

    def test_column_with_width_fails(self):
        self.assertEqual(self.check(self.edited("column", "side_spacing_m", "3")),
                         ["formations.csv:4: side_spacing_m: 0 was expected"])

    def test_hurry_below_one_fails(self):
        self.assertEqual(self.check(self.edited("wedge", "hurry_factor", "0.9")),
                         ["formations.csv:3: hurry_factor: 0.9 is less than the minimum of 1"])

    def test_ease_above_one_fails(self):
        self.assertEqual(self.check(self.edited("wedge", "ease_factor", "1.2")),
                         ["formations.csv:3: ease_factor: 1.2 is greater than the maximum of 1"])

    def test_unknown_column_fails(self):
        lines = [r + ",x" for r in self.ROWS.values()]
        self.assertEqual(self.check(lines, header=self.HEADER + ",extra"),
                         [f"formations.csv:{n}: (row): Additional properties are not allowed ('extra' was unexpected)"
                          for n in (2, 3, 4)])


class CompleteTableOk(unittest.TestCase):
    """load_complete_table reports its own table's status, not a diff of the shared error list (#258)."""

    def load(self, lines, errors):
        """(rows, ok) for a formations.csv made of `lines`, appending to `errors`."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "schema").mkdir()
            schema = validate.DATA / "schema" / "formations.schema.json"
            (Path(d) / "schema" / schema.name).write_text(schema.read_text(encoding="utf-8"), encoding="utf-8")
            (Path(d) / "formations.csv").write_text("\n".join([Formations.HEADER, *lines]) + "\n", encoding="utf-8")
            with mock.patch.object(validate, "DATA", Path(d)):
                return validate.load_complete_table("formations.csv", "formations.schema.json", "id", errors)

    def test_clean_table_is_ok_despite_earlier_errors(self):
        errors = ["units.csv: an earlier, unrelated error"]
        rows, ok = self.load(Formations.ROWS.values(), errors)
        self.assertTrue(ok)
        self.assertEqual([r["id"] for r in rows], ["line", "wedge", "column"])
        self.assertEqual(errors, ["units.csv: an earlier, unrelated error"])

    def test_missing_row_is_not_ok(self):
        errors = ["units.csv: an earlier, unrelated error"]
        rows, ok = self.load([Formations.ROWS["line"], Formations.ROWS["wedge"]], errors)
        self.assertFalse(ok)
        self.assertEqual(len(rows), 2)
        self.assertEqual(errors, ["units.csv: an earlier, unrelated error",
                                  "formations.csv: no row for id 'column'"])

    def test_schema_error_is_not_ok(self):
        errors = []
        _, ok = self.load(Formations().edited("line", "back_spacing_m", "2"), errors)
        self.assertFalse(ok)
        self.assertEqual(errors, ["formations.csv:2: back_spacing_m: 0 was expected"])


# props.md §5's map 01 prop entries, verbatim, except the six village fences (w1, w2, w3, e1, e2, e3) that
# map01-plots.md §2 (#682) and the village density data (#696) removed: each sat on a line that is now a plot
# boundary or a gap. Map 01 holds all 20 already.
PROPS_MAP01 = json.loads("""[
{"id": "farm_tractor", "type": "vehicle", "asset": "tractor", "polygon": [[216, 386], [220, 386], [220, 390], [216, 390]]},
{"id": "farm_trailer", "type": "vehicle", "asset": "trailer", "polygon": [[224, 386], [230, 386], [230, 388], [224, 388]]},
{"id": "farm_car", "type": "vehicle", "asset": "car_parked", "polygon": [[200, 400], [202, 400], [202, 404], [200, 404]]},
{"id": "farm_woodpile_w", "type": "pile", "asset": "woodpile", "polygon": [[170, 400], [172, 400], [172, 404], [170, 404]]},
{"id": "farm_woodpile_e", "type": "pile", "asset": "woodpile", "polygon": [[170, 380], [172, 380], [172, 384], [170, 384]]},
{"id": "farm_manure", "type": "pile", "asset": "manure_heap", "polygon": [[198, 354], [202, 354], [202, 358], [198, 358]]},
{"id": "village_bus_shelter", "type": "shed", "asset": "bus_shelter", "polygon": [[506, 454], [508, 454], [508, 458], [506, 458]]},
{"id": "village_car_burnt", "type": "vehicle", "asset": "car_burnt", "polygon": [[520, 456], [522, 456], [522, 460], [520, 460]]},
{"id": "village_car_street", "type": "vehicle", "asset": "car_parked", "polygon": [[520, 484], [522, 484], [522, 488], [520, 488]]},
{"id": "village_car_drive", "type": "vehicle", "asset": "car_parked", "polygon": [[500, 476], [504, 476], [504, 478], [500, 478]]},
{"id": "village_car_yard", "type": "vehicle", "asset": "car_parked", "polygon": [[566, 566], [568, 566], [568, 570], [566, 570]]},
{"id": "village_woodpile_1", "type": "pile", "asset": "woodpile", "polygon": [[466, 464], [470, 464], [470, 466], [466, 466]]},
{"id": "village_woodpile_2", "type": "pile", "asset": "woodpile", "polygon": [[466, 560], [470, 560], [470, 562], [466, 562]]},
{"id": "village_woodpile_3", "type": "pile", "asset": "woodpile", "polygon": [[564, 500], [568, 500], [568, 502], [564, 502]]},
{"id": "village_shed_1", "type": "shed", "asset": "garden_shed", "polygon": [[466, 492], [468, 492], [468, 494], [466, 494]]},
{"id": "village_shed_2", "type": "shed", "asset": "garden_shed", "polygon": [[554, 472], [556, 472], [556, 474], [554, 474]]},
{"id": "village_shed_3", "type": "shed", "asset": "garden_shed", "polygon": [[562, 532], [564, 532], [564, 534], [562, 534]]},
{"id": "field_sw_bales", "type": "bales", "asset": "hay_bales", "polygon": [[360, 240], [364, 240], [364, 242], [360, 242]]},
{"id": "field_se_bales", "type": "bales", "asset": "hay_bales", "polygon": [[640, 220], [644, 220], [644, 222], [640, 222]]},
{"id": "field_w_bales", "type": "bales", "asset": "hay_bales", "polygon": [[320, 564], [324, 564], [324, 566], [320, 566]]}
]""")


def add_map01_props(features: list) -> None:
    """Append props.md §5's entries that the map does not already hold (by id), so the tests work both
    before and after the sim lane puts them in map.json (#274)."""
    have = {f["id"] for f in features}
    features += [copy.deepcopy(p) for p in PROPS_MAP01 if p["id"] not in have]



def cell_rect(x0, y0, x1, y1):
    """props.md §5: the polygon covering cells x0..x1, y0..y1 (inclusive)."""
    return [[2 * x0, 2 * y0], [2 * x1 + 2, 2 * y0], [2 * x1 + 2, 2 * y1 + 2], [2 * x0, 2 * y1 + 2]]


class Props(unittest.TestCase):
    """#273: map props (props.md §2, §4) on map 01 with the section 5 entries and the plots, exact error lists."""

    W = "maps/greybox_01/map.json"

    def setUp(self):
        import map_checks
        self.mc = map_checks
        data = Path(__file__).resolve().parents[2] / "data"
        folder = data / "maps" / "greybox_01"
        self.map = json.loads((folder / "map.json").read_text(encoding="utf-8"))
        add_map01_props(self.map["features"])
        self.d = json.loads((folder / "dressing.json").read_text(encoding="utf-8"))
        self.props = json.loads((data / "props.json").read_text(encoding="utf-8"))
        self.scn = {s: json.loads((folder / f"scenario_{s}.json").read_text(encoding="utf-8"))
                    for s in ("demo", "hold_wall")}

    def prop(self, pid):
        return next(f for f in self.map["features"] if f["id"] == pid)

    def map_check(self):
        return self.mc.props_map_errors(self.map, "greybox_01", self.props)

    def asset_check(self):
        return self.mc.props_asset_errors(self.map, "greybox_01", self.d)

    def spawn_check(self, s):
        return self.mc.spawn_feature_errors(self.scn[s], s, "greybox_01", self.mc.feature_cells(self.map))

    def test_section5_oracle_is_clean(self):
        from jsonschema import Draft202012Validator
        self.assertEqual(list(Draft202012Validator(validate.load_schema("props.schema.json")).iter_errors(self.props)), [])
        self.assertEqual(list(Draft202012Validator(validate.load_schema("map.schema.json")).iter_errors(self.map)), [])
        self.assertEqual(self.mc.map_errors(self.map, "greybox_01"), [])
        self.assertEqual(self.map_check(), [])
        self.assertEqual(self.asset_check(), [])
        self.assertEqual(self.spawn_check("demo"), [])
        self.assertEqual(self.spawn_check("hold_wall"), [])

    def test_section5_cell_counts_and_doors(self):
        """T-PROP-6's counts (vehicle 27, pile 14, shed 24, fence 213, bales 14) and every building keeps its
        door cells and dressing entrances with the props in place."""
        counts = {}
        for f, cells in self.mc.feature_cells(self.map):
            if self.mc.is_prop(f):
                counts[f["type"]] = counts.get(f["type"], 0) + len(cells)
        self.assertEqual(counts, {"vehicle": 27, "pile": 14, "shed": 24, "fence": 213, "bales": 14})
        errors = []
        mult_foot = {r["class"]: r["mult_foot"]
                     for r in validate.load_complete_table("terrain.csv", "terrain.schema.json", "class", errors)[0]}
        rules = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        bare = json.loads((validate.DATA / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8"))
        self.assertEqual(self.mc.building_table(self.map, rules["garrison"], mult_foot),
                         self.mc.building_table(bare, rules["garrison"], mult_foot))
        self.assertEqual(self.mc.dressing_errors(self.d, "greybox_01", self.map, mult_foot), [])

    def test_map_without_props_skips_counts(self):
        self.map["features"] = [f for f in self.map["features"] if not self.mc.is_prop(f)]
        self.assertEqual(self.map_check(), [])
        self.assertEqual(self.asset_check(), [])

    def test_type_not_in_props_json(self):
        del self.props["props"]["bales"]
        self.assertEqual(self.map_check(), [
            f"{self.W}: prop '{p}': type 'bales' is not in props.json"
            for p in ("field_sw_bales", "field_se_bales", "field_w_bales",
                      "bales_sw_2", "bales_se_2", "bales_s_road", "bales_n_2")])

    def test_shape_must_match_type(self):
        self.props["props"]["shed"]["shape"] = "line"
        self.assertEqual(self.map_check(), [
            f"{self.W}: prop '{p}': type 'shed' needs a line, not a polygon"
            for p in ("village_bus_shelter", "village_shed_1", "village_shed_2", "village_shed_3",
                       "shed_plot_w1", "shed_plot_w3", "privy_w1", "garage_w1", "hen_house_w3", "garage_e1",
                       "privy_e3", "lean_to_e4")])

    def test_polygon_prop_covering_no_cell(self):
        self.prop("farm_car")["polygon"] = [[218, 388], [219, 388], [219, 389], [218, 389]]
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'farm_car' covers 0 cells, needs 1 to 8"])

    def test_polygon_prop_over_max_cells(self):
        self.prop("field_sw_bales")["polygon"] = cell_rect(180, 120, 182, 122)
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'field_sw_bales' covers 9 cells, needs 1 to 8"])

    def test_ring_road(self):
        self.prop("field_sw_bales")["polygon"] = cell_rect(257, 150, 257, 150)
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'field_sw_bales': cell (257, 150) is within 1 cell of "
                                            "road terrain at (256, 149) (clear ring: 2 cells)"])

    def test_ring_track_on_the_prop_itself(self):
        self.prop("field_sw_bales")["polygon"] = cell_rect(190, 250, 190, 250)
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'field_sw_bales': cell (190, 250) is within 1 cell of "
                                            "track terrain at (189, 249) (clear ring: 2 cells)"])

    def test_ring_water(self):
        self.prop("field_w_bales")["polygon"] = cell_rect(75, 150, 75, 150)
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'field_w_bales': cell (75, 150) is within 1 cell of "
                                            "water terrain at (74, 150) (clear ring: 2 cells)"])

    def test_ring_keeps_two_cells_clear(self):
        self.prop("field_w_bales")["polygon"] = cell_rect(76, 150, 76, 150)  # 2 cells from the pond
        self.assertEqual(self.map_check(), [])

    def test_ring_building(self):
        cells = sorted(self.mc.polygon_cells([tuple(p) for p in next(
            f for f in self.map["features"] if f["id"] == "village_house_1")["polygon"]], 512))
        x, y = cells[0]
        self.prop("village_shed_1")["polygon"] = cell_rect(x - 1, y, x - 1, y)
        self.assertIn(f"{self.W}: prop 'village_shed_1': cell ({x - 1}, {y}) is within 1 cell of 'village_house_1' "
                      f"at ({x}, {y}) (clear ring: 2 cells)", self.map_check())

    def test_ring_other_prop(self):
        self.prop("farm_trailer")["polygon"] = cell_rect(111, 193, 112, 193)  # tractor 108..109: 2 cells, fine
        self.assertEqual(self.map_check(), [])
        self.prop("farm_trailer")["polygon"] = cell_rect(110, 193, 111, 193)  # 1 cell: both props report it
        self.assertEqual(self.map_check(), [
            f"{self.W}: prop 'farm_tractor': cell (109, 193) is within 1 cell of 'farm_trailer' at (110, 193) "
            "(clear ring: 2 cells)",
            f"{self.W}: prop 'farm_trailer': cell (110, 193) is within 1 cell of 'farm_tractor' at (109, 193) "
            "(clear ring: 2 cells)"])

    def test_ring_hedge(self):
        self.prop("field_sw_bales")["polygon"] = cell_rect(140, 151, 140, 151)  # hedge_s_west runs along row 150
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'field_sw_bales': cell (140, 151) is within 1 cell of "
                                            "'hedge_s_west' at (140, 150) (clear ring: 2 cells)"])

    def test_ring_gap_cell(self):
        """A fence across the main road: its gap cells are road cells, so the fence is within 0 cells of road."""
        self.prop("fence_plot_w2_lane")["line"] = [[480, 600], [540, 600]]
        self.assertEqual(self.map_check(), [f"{self.W}: prop 'fence_plot_w2_lane': cell (254, 300) is within 1 cell "
                                            "of road terrain at (255, 299) (clear ring: 2 cells)"])
        cells = dict((f["id"], c) for f, c in self.mc.feature_cells(self.map))["fence_plot_w2_lane"]
        self.assertNotIn((255, 300), cells)  # the gap: a road cell is no fence cell

    def test_asset_unknown(self):
        self.prop("farm_car")["asset"] = "car_flying"
        self.assertEqual(self.asset_check(), [
            f"{self.W}: prop 'farm_car': asset 'car_flying' is not in dressing.json assets",
            f"{self.W}: bulky asset 'car_parked': dressing.json areas count 4, map entries draw 3"])

    def test_asset_not_bulky(self):
        self.prop("farm_car")["asset"] = "hedge_mass"
        self.assertIn(f"{self.W}: prop 'farm_car': asset 'hedge_mass' is class 'sim', not 'bulky'", self.asset_check())

    def test_asset_of_another_prop_type(self):
        self.prop("farm_car")["asset"] = "woodpile"
        self.assertEqual(self.asset_check(), [
            f"{self.W}: prop 'farm_car': asset 'woodpile' draws prop 'pile', not 'vehicle'",
            f"{self.W}: bulky asset 'car_parked': dressing.json areas count 4, map entries draw 3",
            f"{self.W}: bulky asset 'woodpile': dressing.json areas count 5, map entries draw 6"])

    def test_bulky_count_mismatch(self):
        self.map["features"] = [f for f in self.map["features"] if f["id"] != "fence_plot_e3_e4"]
        self.assertEqual(self.asset_check(), [
            f"{self.W}: bulky asset 'fence_garden': dressing.json areas count 16, map entries draw 15"])

    def test_props_without_dressing(self):
        self.assertEqual(self.mc.props_asset_errors(self.map, "greybox_01", None),
                         [f"{self.W}: 53 prop entries name assets, but there is no dressing.json"])

    def test_spawn_near_prop(self):
        # village_shed_2 cell (277, 236), centre (555, 473): 38 m (Chebyshev). The east plot back fence is 32 m away
        # (cell (289, 233), centre (579, 467)), a correct second finding now that the plots stand.
        self.scn["hold_wall"]["forces"][0]["at"] = [590, 435]
        self.assertEqual(self.spawn_check("hold_wall"), [
            "maps/greybox_01/scenario_hold_wall.json: force 0 (adc_rifle_squad): (590, 435) is 38 m from prop "
            "'village_shed_2' cell (277, 236), needs 40 m",
            "maps/greybox_01/scenario_hold_wall.json: force 0 (adc_rifle_squad): (590, 435) is 32 m from prop "
            "'fence_plot_east_back' cell (289, 233), needs 40 m"])

    def test_demo_spawn_near_feature(self):
        self.scn["demo"]["forces"][1]["at"] = [398, 60]
        self.assertEqual(self.spawn_check("demo"), [
            "maps/greybox_01/scenario_demo.json: force 1 (adc_rifle_squad): (398, 60) is 98 m from feature "
            "'hedge_sw_side' cell (150, 70), needs 100 m (demo spawn clearance)"])

    def test_demo_spawn_near_prop(self):
        self.prop("field_se_bales")["polygon"] = cell_rect(310, 70, 311, 70)  # 40 cells north of (620, 60)
        errs = self.spawn_check("demo")
        self.assertIn("maps/greybox_01/scenario_demo.json: force 2 (adc_rifle_squad): (620, 60) is 80 m from feature "
                      "'field_se_bales' cell (310, 70), needs 100 m (demo spawn clearance)", errs)

    def run_main(self, edit):
        return run_main_on_copy(edit)

    def test_main_accepts_map01_with_section5_props(self):
        def add_props(data):
            path = data / "maps" / "greybox_01" / "map.json"
            m = json.loads(path.read_text(encoding="utf-8"))
            add_map01_props(m["features"])
            path.write_text(json.dumps(m), encoding="utf-8")
        code, lines = self.run_main(add_props)
        self.assertEqual(code, 0, lines)

    def test_main_reports_props_json_schema_errors(self):
        def drop_fence(data):
            doc = json.loads((data / "props.json").read_text(encoding="utf-8"))
            del doc["props"]["fence"]
            (data / "props.json").write_text(json.dumps(doc), encoding="utf-8")
        code, lines = self.run_main(drop_fence)
        self.assertEqual((code, lines), (1, ["Data validation FAILED:",
                                             "  - props.json: props: 'fence' is a required property"]))

    def test_fence_cell_is_not_a_door(self):
        """#273 item 6: a fence is a linear feature, so the cell it takes beside a building is no door."""
        m = {"size_m": 40, "default_terrain": "open", "terrain": [], "features": [
            {"id": "b", "type": "building", "height_m": 4, "kind": "house", "polygon": cell_rect(5, 5, 6, 6)},
            {"id": "f", "type": "fence", "asset": "fence_garden", "line": [[9, 11], [9, 13]]}]}
        (_, _, _, doors), = self.mc.building_footprints(m, {"open": 1.2})
        self.assertNotIn((4, 5), doors)
        self.assertNotIn((4, 6), doors)
        self.assertIn((7, 5), doors)


class BuildingDamage(unittest.TestCase):
    """#296: buildings.md §19.15 checks on combat_rules.json `building_damage`, map buildings and battle files,
    exact error lists."""

    W = "combat_rules.json: building_damage"
    M = "maps/greybox_01/map.json"
    B = "maps/greybox_01/battle_assault_example.json"

    def setUp(self):
        import copy
        import map_checks
        self.mc = map_checks
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.bd, self.g = self.doc["building_damage"], self.doc["garrison"]
        self.map = copy.deepcopy(json.loads((data / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8")))
        self.battle = json.loads((data / "maps" / "greybox_01" / "battle_assault_example.json").read_text(encoding="utf-8"))
        errors = []
        self.mult_foot = {r["class"]: r["mult_foot"]
                          for r in validate.load_complete_table("terrain.csv", "terrain.schema.json", "class", errors)[0]}
        self.assertEqual(errors, [])

    def battle_check(self):
        return self.mc.battle_building_errors(self.battle, "battle_assault_example.json", "greybox_01", self.map)

    def test_repository_block_is_clean(self):
        self.assertEqual(validate.building_damage_errors(self.doc), [])

    def test_structure_per_hit_keys_are_he_weapons(self):                  # 1
        self.bd.setdefault("structure_per_hit", {})["mortar_60"] = 6
        self.assertEqual(validate.building_damage_errors(self.doc),
                         [f"{self.W}.structure_per_hit: 'mortar_60' is not a he.weapons key"])

    def test_structure_per_hit_may_be_absent(self):                        # 1, #614 drops the key
        self.bd.pop("structure_per_hit", None)
        self.assertEqual(validate.building_damage_errors(self.doc), [])

    def test_min_pct_strictly_ascending(self):                             # 2
        self.bd["states"][1]["min_pct"] = 40  # light == structural
        self.assertEqual(validate.building_damage_errors(self.doc),
                         [f"{self.W}.states.structural: min_pct 40 must be above light min_pct 40"])

    def test_map_01_facades_hold_a_full_garrison(self):                    # 3, §19.4 table
        rows = self.mc.building_table(self.map, self.g, self.mult_foot)
        self.assertEqual(min(r["facade"] - r["capacity"] for r in rows), 8)  # village_church: 32 - 24
        self.assertEqual(self.mc.garrison_map_errors(self.map, "greybox_01", self.g, self.mult_foot), [])

    def test_facade_must_cover_capacity(self):                             # 3
        # A 6 x 6-cell, 3-floor block at 20 m2 a man: capacity 36 x 4 x 3 // 20 = 21, facade 20, slots 60.
        self.g["m2_per_soldier"] = 20
        self.map["features"].append({"id": "tower_block", "type": "building", "height_m": 12,
                                     "polygon": [[300, 300], [312, 300], [312, 312], [300, 312]]})
        self.assertEqual(self.mc.garrison_map_errors(self.map, "greybox_01", self.g, self.mult_foot),
                         [f"{self.M}: building 'tower_block': 20 facade cells < capacity 21 "
                          "(a full garrison must fit on the ground floor)"])

    def test_battle_buildings_are_map_buildings_once(self):                # 4
        self.assertEqual(self.battle_check(), [])
        self.battle["buildings"] = [{"id": "farmhouse", "damage": 30}, {"id": "farm_barn", "damage": 300}]
        self.assertEqual(self.battle_check(), [])
        self.battle["buildings"] += [{"id": "village_well", "damage": 5}, {"id": "farmhouse", "damage": 1}]
        self.assertEqual(self.battle_check(),
                         [f"{self.B}: buildings[2]: 'village_well' is not a building of map 'greybox_01'",
                          f"{self.B}: building 'farmhouse' is listed more than once"])

    def test_non_building_feature_is_not_a_building(self):                 # 4
        wall = next(f["id"] for f in self.map["features"] if f["type"] != "building")
        self.battle["buildings"] = [{"id": wall, "damage": 10}]
        self.assertEqual(self.battle_check(),
                         [f"{self.B}: buildings[0]: '{wall}' is not a building of map 'greybox_01'"])

    def test_main_runs_battle_checks_after_the_schema(self):               # wiring
        def edit(bad_id, damage):
            def go(data):
                path = data / "maps" / "greybox_01" / "battle_assault_example.json"
                b = json.loads(path.read_text(encoding="utf-8"))
                b["buildings"] = [{"id": bad_id, "damage": damage}]
                path.write_text(json.dumps(b), encoding="utf-8")
            return go
        code, lines = run_main_on_copy(edit("no_such_house", 10))
        self.assertEqual(code, 1)
        self.assertEqual([ln for ln in lines if ln.startswith("  -")],
                         [f"  - {self.B}: buildings[0]: 'no_such_house' is not a building of map 'greybox_01'"])

        def bad_map(data):  # a schema-invalid map.json skips its battle files (no cross-check on a bad map)
            edit("no_such_house", 10)(data)
            path = data / "maps" / "greybox_01" / "map.json"
            m = json.loads(path.read_text(encoding="utf-8"))
            del m["features"]
            path.write_text(json.dumps(m), encoding="utf-8")
        code, lines = run_main_on_copy(bad_map)
        self.assertEqual(code, 1)
        self.assertEqual([ln for ln in lines if ln.startswith("  -")],
                         [f"  - {self.M}: 'features' is a required property"])
        code, lines = run_main_on_copy(edit("no_such_house", 0))  # schema: damage >= 1; no cross-check
        self.assertEqual(code, 1)
        self.assertEqual([ln for ln in lines if ln.startswith("  -")],
                         [f"  - {self.B}: buildings/0/damage: 0 is less than the minimum of 1"])


class Missiles(unittest.TestCase):
    """#382: cross-checks on combat_rules.json `missiles` (vehicles.md §10.5), on the §10.5 block as a
    fixture until #383 adds it to the repository; exact error lists."""

    W = "combat_rules.json: missiles"
    BLOCK = {
        "weapons": {
            "atgm_light": {"guidance": "fire_and_forget", "speed_mps": 140, "min_range_m": 150},
            "atgm_command": {"guidance": "command", "speed_mps": 200, "min_range_m": 80},
            "atgm_heavy": {"guidance": "command", "speed_mps": 300, "min_range_m": 100},
        },
        "smoke_lost_ff": 0.5,
        "warning_classes": ["mbt", "ifv"],
        "warning_react_s": 1.0,
    }

    def setUp(self):
        import csv
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        with open(data / "weapons.csv", encoding="utf-8", newline="") as f:
            self.weapons = {r["id"]: {**r, "range_m": float(r["range_m"])} for r in csv.DictReader(f)}
        self.doc["missiles"] = copy.deepcopy(self.BLOCK)
        self.ms = self.doc["missiles"]

    def check(self):
        return validate.missiles_errors(self.doc, self.weapons)

    def test_spec_block_is_clean(self):
        # Also covers PR #389's atgm_command row: kind atgm, range_m 2000 above its 80 m min range.
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["missiles"]
        self.assertEqual(self.check(), [])

    def test_weapon_must_be_in_weapons_csv(self):
        self.ms["weapons"]["atgm_ghost"] = {"guidance": "command", "speed_mps": 200, "min_range_m": 80}
        self.assertEqual(self.check(), [f"{self.W}.weapons.atgm_ghost: not a weapons.csv id"])

    def test_weapon_must_be_kind_atgm(self):
        self.ms["weapons"]["rifle_556"] = {"guidance": "command", "speed_mps": 200, "min_range_m": 80}
        self.assertEqual(self.check(), [f"{self.W}.weapons.rifle_556: is kind 'small_arms', not 'atgm'"])

    def test_min_range_must_be_below_weapon_range(self):
        self.ms["weapons"]["atgm_command"]["min_range_m"] = 2000  # LT-3 range_m is 2000
        self.assertEqual(self.check(),
                         [f"{self.W}.weapons.atgm_command: min_range_m 2000 must be below range_m 2000.0"])

    def test_warning_class_must_be_a_unit_class(self):
        self.ms["warning_classes"].append("hovercraft")
        self.assertEqual(self.check(), [f"{self.W}.warning_classes: 'hovercraft' is not a unit class"])

    def test_schema_requires_air(self):
        # missiles_errors reads unit_classes[c]["air"] unguarded: safe because it runs only on a schema-valid
        # file, and every unit_classes row must have `air`. Pin that, so a schema change can't make it a KeyError.
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertEqual(schema["properties"]["unit_classes"]["additionalProperties"], {"$ref": "#/$defs/classRow"})
        self.assertIn("air", schema["$defs"]["classRow"]["required"])

    def test_warning_class_must_not_be_air(self):
        self.ms["warning_classes"].append("helicopter")
        self.assertEqual(self.check(), [f"{self.W}.warning_classes: 'helicopter' is an air class"])

    def test_main_runs_the_check(self):
        # End to end on a copy of data/: the schema has no `missiles` until #383, so the copy's schema gets a
        # permissive one, and load_schema (cached on the real data/) is swapped for an uncached reader.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["missiles"] = copy.deepcopy(self.BLOCK)
            doc["missiles"]["warning_classes"].append("helicopter")
            path.write_text(json.dumps(doc), encoding="utf-8")
            spath = data / "schema" / "combat_rules.schema.json"
            schema = json.loads(spath.read_text(encoding="utf-8"))
            schema["properties"].setdefault("missiles", {"type": "object"})
            spath.write_text(json.dumps(schema), encoding="utf-8")

        def uncached(name):
            return json.loads((validate.DATA / "schema" / name).read_text(encoding="utf-8"))
        with mock.patch.object(validate, "load_schema", uncached):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn(f"{self.W}.warning_classes: 'helicopter' is an air class", "\n".join(lines))


class Hulks(unittest.TestCase):
    """#1334: cross-checks on combat_rules.json `hulks` (wrecks.md §10), on the repository's own block; each check
    with a passing and a failing input; exact error lists."""

    W = "combat_rules.json: hulks"

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.assertIn("hulks", self.doc)  # the repo block this class checks must exist (review lesson 178)
        self.hk = self.doc["hulks"]

    def check(self):
        return validate.hulks_errors(self.doc)

    def test_repo_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["hulks"]
        self.doc["los"]["peek_cells"] = 1  # would fail check 4 if the block were read
        self.assertEqual(self.check(), [])

    def test_square_footprint_is_clean(self):
        self.hk["footprint_m"]["mbt"] = {"length_m": 3.6, "width_m": 3.6}
        self.assertEqual(self.check(), [])

    def test_footprint_wider_than_long_is_an_error(self):
        self.hk["footprint_m"]["mbt"] = {"length_m": 3.0, "width_m": 3.6}
        self.assertEqual(self.check(), [f"{self.W}.footprint_m.mbt: length_m 3.0 is below width_m 3.6"])

    def test_missing_crew_class_is_an_error(self):
        del self.hk["footprint_m"]["aa"]
        self.assertEqual(self.check(),
                         [f"{self.W}.footprint_m has no row for vehicle class 'aa' (vehicle_damage.crew has it)"])

    def test_extra_class_is_an_error(self):
        self.hk["footprint_m"]["infantry"] = {"length_m": 1.0, "width_m": 1.0}
        self.assertEqual(self.check(), [f"{self.W}.footprint_m: 'infantry' is not a vehicle_damage.crew class"])

    def test_several_missing_and_extra_classes_are_reported_in_sorted_order(self):
        del self.hk["footprint_m"]["truck"]
        del self.hk["footprint_m"]["aa"]
        self.hk["footprint_m"]["zeta"] = {"length_m": 1.0, "width_m": 1.0}
        self.hk["footprint_m"]["engineer"] = {"length_m": 1.0, "width_m": 1.0}
        self.assertEqual(self.check(), [
            f"{self.W}.footprint_m has no row for vehicle class 'aa' (vehicle_damage.crew has it)",
            f"{self.W}.footprint_m has no row for vehicle class 'truck' (vehicle_damage.crew has it)",
            f"{self.W}.footprint_m: 'engineer' is not a vehicle_damage.crew class",
            f"{self.W}.footprint_m: 'zeta' is not a vehicle_damage.crew class",
        ])

    def test_smoke_ending_with_the_fire_is_clean(self):
        self.hk["burning"]["smoke"]["build_s"] = 150
        self.hk["burning"]["smoke"]["fade_s"] = 30
        self.assertEqual(self.check(), [])  # 150 + 30 == burn_s 180

    def test_smoke_outlasting_the_fire_is_an_error(self):
        self.hk["burning"]["smoke"]["build_s"] = 151
        self.hk["burning"]["smoke"]["fade_s"] = 30
        self.assertEqual(self.check(), [f"{self.W}.burning.smoke: build_s 151 + fade_s 30 exceeds burning.burn_s 180"])

    def test_immobilised_needs_peek_reach_two(self):
        self.doc["los"]["peek_cells"] = 1
        self.assertEqual(self.check(), [f"{self.W}.immobilised: needs los.peek_cells >= 2 (is 1), or a live "
                                        f"immobilised vehicle is hidden by its own hulk"])

    def test_immobilised_needs_hulk_peek(self):
        self.doc["features"]["hulk"]["peek"] = False
        self.assertEqual(self.check(), [f"{self.W}.immobilised: needs features.hulk.peek true, or a live "
                                        f"immobilised vehicle is hidden by its own hulk"])

    def test_without_immobilised_peek_is_not_required(self):
        self.hk["immobilised"] = False
        self.doc["los"]["peek_cells"] = 1
        self.doc["features"]["hulk"]["peek"] = False
        self.assertEqual(self.check(), [])


class HeightSight(unittest.TestCase):
    """#1322: cross-checks on combat_rules.json `height_sight` (height-sight.md §2.1), on the repository's own
    block; exact error lists."""

    W = "combat_rules.json: height_sight"

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        self.assertIn("height_sight", self.doc)  # the repo block this class checks must exist (review lesson 178)
        self.hs = self.doc["height_sight"]

    def check(self):
        return validate.height_sight_errors(self.doc)

    def test_repo_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["height_sight"]
        self.assertEqual(self.check(), [])

    def test_stances_must_rise_strictly(self):
        self.hs["stance_m"] = {"standing": 1.6, "crouched": 1.6, "prone": 0.4}
        self.assertEqual(self.check(), [f"{self.W}.stance_m: crouched 1.6 must be below standing 1.6"])

    def test_prone_above_crouched_is_an_error(self):
        self.hs["stance_m"] = {"standing": 1.6, "crouched": 0.3, "prone": 0.4}
        self.assertEqual(self.check(), [f"{self.W}.stance_m: prone 0.4 must be below crouched 0.3"])

    def test_hull_above_sight_is_an_error(self):
        self.hs["class_m"]["mbt"] = {"sight_m": 2.4, "hull_m": 2.5}
        self.assertEqual(self.check(), [f"{self.W}.class_m.mbt: hull_m 2.5 must not exceed sight_m 2.4"])

    def test_hull_equal_to_sight_is_clean(self):
        self.hs["class_m"]["mbt"] = {"sight_m": 2.4, "hull_m": 2.4}
        self.assertEqual(self.check(), [])

    def test_missing_vehicle_class_is_an_error(self):
        del self.hs["class_m"]["aa"]
        self.assertEqual(self.check(), [f"{self.W}.class_m has no row for ground vehicle class 'aa'"])

    def test_infantry_row_is_not_a_vehicle_class(self):
        self.hs["class_m"]["infantry"] = {"sight_m": 1.6, "hull_m": 1.0}
        self.assertEqual(self.check(), [f"{self.W}.class_m: 'infantry' is not a ground vehicle class"])

    def test_air_class_row_is_an_error(self):
        self.hs["class_m"]["helicopter"] = {"sight_m": 3.0, "hull_m": 2.0}
        self.assertEqual(self.check(), [f"{self.W}.class_m: 'helicopter' is not a ground vehicle class"])


class Transport(unittest.TestCase):
    """#398: cross-checks on combat_rules.json `transport` (transport.md §18), on the §2-§3 block as a
    fixture until #399 adds it to the repository; one negative test per check; exact error lists."""

    W = "combat_rules.json: transport"
    BLOCK = {
        "seats": {"adc_apc": 9, "adc_ifv": 9, "edp_apc": 8, "edp_ifv": 8, "psa_apc": 9, "psa_ifv": 9,
                  "scu_apc": 8, "scu_ifv": 8, "dsa_apc": 8, "dsa_ifv": 7, "iof_apc": 8, "iof_ifv": 8},
        "ramp_offset_m": 4.0, "board_radius_m": 3.0, "ramp_max_speed_mps": 0.5, "ramp_s": 1.0, "interval_s": 0.5,
    }

    def setUp(self):
        import csv
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        with open(data / "units.csv", encoding="utf-8", newline="") as f:
            self.units = {r["id"]: {**r, "size": int(r["size"])} for r in csv.DictReader(f)}
        self.doc["transport"] = copy.deepcopy(self.BLOCK)
        self.tr = self.doc["transport"]

    def check(self):
        return validate.transport_errors(self.doc, self.units)

    def test_spec_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["transport"]
        self.assertEqual(self.check(), [])

    def test_seat_key_must_be_a_unit(self):                                # 1
        self.tr["seats"]["adc_hovercraft"] = 9
        self.assertEqual(self.check(), [f"{self.W}.seats.adc_hovercraft: not a units.csv id"])

    def test_seat_key_must_be_apc_or_ifv_class(self):                      # 1
        self.tr["seats"]["adc_mbt"] = 9
        self.assertEqual(self.check(), [f"{self.W}.seats.adc_mbt: is class 'mbt', not one of ['apc', 'ifv']"])

    def test_seats_must_fit_every_nine_man_adc_squad(self):                # 2
        self.tr["seats"]["adc_ifv"] = 8  # ADC rifle and air assault squads are 9
        self.assertEqual(self.check(), [
            f"{self.W}.seats.adc_ifv: 8 seats cannot carry adc_rifle_squad whole (size 9)",
            f"{self.W}.seats.adc_ifv: 8 seats cannot carry adc_air_assault_squad whole (size 9)"])

    def test_seats_must_fit_every_rider_not_only_rifle(self):              # 2, stricter reading
        # transport.md §1: engineers are riders too. ADC engineers are 8, every ADC rifle squad 9: with the
        # rifle squads cut to 7 only the engineers break the 7-seat carrier.
        for u in ("adc_rifle_squad", "adc_air_assault_squad"):
            self.units[u]["size"] = 7
        self.tr["seats"]["adc_apc"] = 7
        self.assertEqual(self.check(),
                         [f"{self.W}.seats.adc_apc: 7 seats cannot carry adc_combat_engineers whole (size 8)"])

    def test_seats_ignore_other_factions_and_vehicles(self):               # 2
        # DSA's largest rider is 7: a 7-seat DSA carrier is fine although ADC squads are 9 and its MBT is 1.
        self.assertEqual(self.tr["seats"]["dsa_ifv"], 7)
        self.assertEqual(self.check(), [])

    def test_board_radius_must_be_below_ramp_offset(self):                 # 3
        self.tr["board_radius_m"] = 5.0
        self.assertEqual(self.check(),
                         [f"{self.W}.board_radius_m 5.0 must be below ramp_offset_m 4.0"])

    def test_board_radius_equal_to_ramp_offset_fails(self):                # 3, strict <
        self.tr["board_radius_m"] = 4.0
        self.assertEqual(self.check(),
                         [f"{self.W}.board_radius_m 4.0 must be below ramp_offset_m 4.0"])

    def test_schema_requires_rider_flags(self):
        # transport_errors reads unit_classes[c]["uses_cover"] and ["air"] unguarded: safe only on a
        # schema-valid file. Pin that, so a schema change can't make it a KeyError.
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertEqual(schema["properties"]["unit_classes"]["additionalProperties"], {"$ref": "#/$defs/classRow"})
        self.assertTrue({"uses_cover", "air"} <= set(schema["$defs"]["classRow"]["required"]))

    def test_block_without_schema_is_a_schema_error_not_a_crash(self):
        # transport_errors reads seats, board_radius_m and ramp_offset_m unguarded: main() runs it only on a
        # schema-valid file, so a malformed block is a schema error, never a KeyError. Holds on either schema:
        # today the top-level additionalProperties: false rejects the whole block; once #399 adds a
        # `transport` schema, it rejects seats of the wrong type and the missing ramp keys.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["transport"] = {"seats": "nine"}  # no ramp keys, seats of the wrong type
            path.write_text(json.dumps(doc), encoding="utf-8")

        def uncached(name):
            return json.loads((validate.DATA / "schema" / name).read_text(encoding="utf-8"))
        with mock.patch.object(validate, "load_schema", uncached):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "Data validation FAILED:")
        errors = lines[1:]
        self.assertTrue(errors, lines)
        schema_error = re.compile(r"^  - combat_rules\.json: (transport(/\S+)?: |Additional properties .*'transport')")
        for line in errors:  # every error is a schema error about the block; none is a transport_errors line
            self.assertRegex(line, schema_error)
            self.assertNotIn(f"{self.W}.", line)

    def test_main_runs_the_check(self):
        # End to end on a copy of data/: the schema has no `transport` until #399, so the copy's schema gets
        # a permissive one, and load_schema (cached on the real data/) is swapped for an uncached reader.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["transport"] = copy.deepcopy(self.BLOCK)
            doc["transport"]["seats"]["adc_mbt"] = 9
            path.write_text(json.dumps(doc), encoding="utf-8")
            spath = data / "schema" / "combat_rules.schema.json"
            schema = json.loads(spath.read_text(encoding="utf-8"))
            schema["properties"].setdefault("transport", {"type": "object"})
            spath.write_text(json.dumps(schema), encoding="utf-8")

        def uncached(name):
            return json.loads((validate.DATA / "schema" / name).read_text(encoding="utf-8"))
        with mock.patch.object(validate, "load_schema", uncached):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn(f"{self.W}.seats.adc_mbt: is class 'mbt', not one of ['apc', 'ifv']", "\n".join(lines))


def uncached_schema(name):
    """load_schema without its cache, for main() runs on a copy of data/ whose schema a test edits."""
    return json.loads((validate.DATA / "schema" / name).read_text(encoding="utf-8"))


class Optics(unittest.TestCase):
    """#421: cross-checks on combat_rules.json `optics` (combat.md §2.6), on the §2.6 block as a fixture
    until #422 adds it to the repository; one negative test per check; exact error lists."""

    W = "combat_rules.json: optics.units"
    BLOCK = {
        "doc": "Per-unit overrides of unit_classes spot_range_m and posture.stationary (combat.md 2.6, #325).",
        "units": {
            "adc_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35},
            "edp_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35},
            "dsa_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35},
            "iof_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35},
            "psa_drone_team": {"spot_range_m": 600, "stationary_posture": 0.35},
            "edp_sniper": {"spot_range_m": 600, "stationary_posture": 0.30},
            "scu_raid_group": {"spot_range_m": 600},
        },
    }

    def setUp(self):
        import csv
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))
        with open(data / "units.csv", encoding="utf-8", newline="") as f:
            self.units = {r["id"]: r for r in csv.DictReader(f)}
        self.doc["optics"] = copy.deepcopy(self.BLOCK)
        self.ou = self.doc["optics"]["units"]

    def check(self):
        return validate.optics_errors(self.doc, self.units)

    def test_spec_block_is_clean(self):                                    # (c)
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):                            # (d)
        del self.doc["optics"]
        self.assertEqual(self.check(), [])

    def test_empty_units_is_clean(self):
        self.doc["optics"]["units"] = {}
        self.assertEqual(self.check(), [])

    def test_key_must_be_a_unit(self):                                     # 1, (a)
        self.ou["xyz_recon"] = {"spot_range_m": 600}
        self.assertEqual(self.check(), [f"{self.W}.xyz_recon: not a units.csv id"])

    def test_unit_must_not_be_air(self):                                   # 2, (b)
        self.ou["adc_uav"] = {"spot_range_m": 600}
        self.assertEqual(self.check(),
                         [f"{self.W}.adc_uav: is class 'drone', an air class (outside ground spotting)"])

    def test_unit_of_unknown_class_fails(self):                            # 2, stricter reading
        # Unreachable on valid data (units schema class enum = unit_classes keys), but a unit whose class
        # is not a unit class, or a row with no class at all, cannot be shown to be ground.
        self.units["adc_recon_team"] = {**self.units["adc_recon_team"], "class": "hovercraft"}
        del self.units["edp_sniper"]["class"]
        self.assertEqual(self.check(), [f"{self.W}.adc_recon_team: class 'hovercraft' is not a unit class",
                                        f"{self.W}.edp_sniper: class 'None' is not a unit class"])

    def test_schema_requires_air(self):
        # optics_errors reads unit_classes[c]["air"] unguarded: safe only on a schema-valid file.
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertEqual(schema["properties"]["unit_classes"]["additionalProperties"], {"$ref": "#/$defs/classRow"})
        self.assertIn("air", schema["$defs"]["classRow"]["required"])

    def test_schema_bounds_on_entries(self):
        # combat.md §2.6 / T-OPT-5: the schema (#422) owns each entry's shape. Turns on once #422 adds an
        # `optics` schema, and pins it to the spec: spot_range_m required, > 0, <= 2000; stationary_posture
        # optional, > 0, <= 1; no other key in an entry.
        schema = validate.load_schema("combat_rules.schema.json")
        if "optics" not in schema["properties"]:
            self.skipTest("no optics schema until #422")
        doc = self.doc

        def errs(entry):
            doc["optics"]["units"] = {"adc_recon_team": entry}
            return validate.schema_errors("combat_rules.json", doc, "combat_rules.schema.json")
        self.assertEqual(errs({"spot_range_m": 2000, "stationary_posture": 1}), [])
        self.assertEqual(errs({"spot_range_m": 0.5}), [])
        for bad in ({}, {"stationary_posture": 0.35}, {"spot_range_m": 0}, {"spot_range_m": 2001},
                    {"spot_range_m": "600"}, {"spot_range_m": 600, "stationary_posture": 0},
                    {"spot_range_m": 600, "stationary_posture": 1.01},
                    {"spot_range_m": 600, "signature": 0.5}):
            with self.subTest(entry=bad):
                self.assertTrue(errs(bad))

    def test_block_without_schema_is_a_schema_error_not_a_crash(self):
        # optics_errors reads optics.units unguarded: main() runs it only on a schema-valid file, so a
        # malformed block is a schema error, never a KeyError or TypeError. Holds on either schema: today the
        # top-level additionalProperties: false rejects the whole block; once #422 adds an `optics` schema,
        # it rejects units of the wrong type.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["optics"] = {"units": ["adc_recon_team"]}
            path.write_text(json.dumps(doc), encoding="utf-8")

        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "Data validation FAILED:")
        errors = lines[1:]
        self.assertTrue(errors, lines)
        schema_error = re.compile(r"^  - combat_rules\.json: (optics(/\S+)?: |Additional properties .*'optics')")
        for line in errors:  # every error is a schema error about the block; none is an optics_errors line
            self.assertRegex(line, schema_error)
            self.assertNotIn(f"{self.W}.", line)

    def test_main_runs_the_check(self):
        # End to end on a copy of data/: the schema has no `optics` until #422, so the copy's schema gets a
        # permissive one, and load_schema (cached on the real data/) is swapped for an uncached reader.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["optics"] = copy.deepcopy(self.BLOCK)
            doc["optics"]["units"]["xyz_recon"] = {"spot_range_m": 600}
            doc["optics"]["units"]["adc_uav"] = {"spot_range_m": 600}
            path.write_text(json.dumps(doc), encoding="utf-8")
            spath = data / "schema" / "combat_rules.schema.json"
            schema = json.loads(spath.read_text(encoding="utf-8"))
            schema["properties"].setdefault("optics", {"type": "object"})
            spath.write_text(json.dumps(schema), encoding="utf-8")

        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines[1:], [
            f"  - {self.W}.xyz_recon: not a units.csv id",
            f"  - {self.W}.adc_uav: is class 'drone', an air class (outside ground spotting)"])

    def test_main_accepts_the_spec_block(self):                            # (c) end to end
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["optics"] = copy.deepcopy(self.BLOCK)
            path.write_text(json.dumps(doc), encoding="utf-8")
            spath = data / "schema" / "combat_rules.schema.json"
            schema = json.loads(spath.read_text(encoding="utf-8"))
            schema["properties"].setdefault("optics", {"type": "object"})
            spath.write_text(json.dumps(schema), encoding="utf-8")

        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(edit)
        self.assertEqual((code, lines[1:] if code else []), (0, []), lines)


def permit_breach_schema(data: Path) -> None:
    """Give a copy of data/'s combat_rules schema a permissive `breach` block and ai level `breach_max_m`, as
    #447 will add strict ones; a schema that has them already (after #447) is left as it is."""
    spath = data / "schema" / "combat_rules.schema.json"
    schema = json.loads(spath.read_text(encoding="utf-8"))
    schema["properties"].setdefault("breach", {"type": "object"})
    level = schema["properties"]["ai"]["properties"]["levels"]["additionalProperties"]
    level["properties"].setdefault("breach_max_m", {"type": "number"})
    spath.write_text(json.dumps(schema), encoding="utf-8")


class Arcs(unittest.TestCase):
    """#927: cross-checks on combat_rules.json `arcs` (arcs.md §2.5), on the repository's own block; one
    negative test per check; exact error lists."""

    W = "combat_rules.json: arcs"

    def setUp(self):
        self.doc = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        load_errors: list[str] = []
        # load_rows, as main() does: units.csv weapons become a list (a raw csv string would let a
        # substring such as 'gpmg' pass the membership test).
        self.units = {u["id"]: u for u in validate.load_rows("units.csv", "units.schema.json", load_errors)}
        self.weapons = {w["id"]: w for w in validate.load_rows("weapons.csv", "weapons.schema.json", load_errors)}
        self.assertEqual(load_errors, [])
        self.assertIn("arcs", self.doc, "the repository's arcs block (#931) is the passing fixture")
        self.arcs = self.doc["arcs"]

    def check(self):
        return validate.arcs_errors(self.doc, self.units, self.weapons)

    def test_repository_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["arcs"]
        self.assertEqual(self.check(), [])

    def test_turret_key_must_be_a_unit(self):                              # 1
        self.arcs["turrets"]["adc_hovertank"] = {"traverse_degs": 40}
        self.assertEqual(self.check(), [f"{self.W}.turrets.adc_hovertank: not a units.csv id"])

    def test_turret_must_be_a_ground_vehicle(self):                        # 1
        self.arcs["turrets"]["adc_mg_team"] = {"traverse_degs": 40}
        self.assertEqual(self.check(), [
            f"{self.W}.turrets.adc_mg_team: has mobility 'foot', not one of ['wheeled', 'tracked']"])

    def test_turret_must_not_be_air(self):                                 # 1: air by mobility and by class
        self.arcs["turrets"]["adc_uav"] = {"traverse_degs": 40}
        self.assertEqual(self.check(), [
            f"{self.W}.turrets.adc_uav: has mobility 'air', not one of ['wheeled', 'tracked']",
            f"{self.W}.turrets.adc_uav: is class 'drone', an air class"])

    def test_turret_air_class_fails_on_its_own(self):                      # 1: the class test is not
        self.units["adc_uav"] = {**self.units["adc_uav"], "mobility": "wheeled"}  # shadowed by mobility
        self.arcs["turrets"]["adc_uav"] = {"traverse_degs": 40}
        self.assertEqual(self.check(), [f"{self.W}.turrets.adc_uav: is class 'drone', an air class"])

    def test_turret_of_unknown_class_fails(self):                          # 1, stricter reading (as optics)
        self.units["adc_mbt"] = {**self.units["adc_mbt"], "class": "hovercraft"}
        self.assertEqual(self.check(), [f"{self.W}.turrets.adc_mbt: class 'hovercraft' is not a unit class"])

    def test_team_key_must_be_a_unit(self):                                # 2
        self.arcs["teams"]["adc_nobody"] = {"weapons": ["gpmg_762"], "arc_deg": 90, "setup_s": 3,
                                            "teardown_s": 2}
        self.assertEqual(self.check(), [f"{self.W}.teams.adc_nobody: not a units.csv id"])

    def test_team_must_be_on_foot(self):                                   # 2
        self.arcs["teams"]["adc_mbt"] = {"weapons": ["gpmg_762"], "arc_deg": 90, "setup_s": 3, "teardown_s": 2}
        self.assertEqual(self.check(), [f"{self.W}.teams.adc_mbt: has mobility 'tracked', not 'foot'"])

    def test_team_weapon_must_be_carried(self):                            # 2
        self.arcs["teams"]["adc_mg_team"]["weapons"] = ["gpmg_762", "atgm_light"]
        self.assertEqual(self.check(), [
            f"{self.W}.teams.adc_mg_team.weapons: 'atgm_light' is not one of the unit's weapons ['gpmg_762']"])

    def test_team_weapon_prefix_is_not_a_match(self):                      # 2: list membership, not substring
        self.arcs["teams"]["adc_mg_team"]["weapons"] = ["gpmg"]
        self.assertEqual(self.check(), [
            f"{self.W}.teams.adc_mg_team.weapons: 'gpmg' is not one of the unit's weapons ['gpmg_762']"])

    def test_team_weapon_listed_twice_is_a_schema_error(self):             # 2: "no weapon twice" is the schema's
        self.arcs["teams"]["adc_mg_team"]["weapons"] = ["gpmg_762", "gpmg_762"]
        self.assertTrue(validate.schema_errors("combat_rules.json", self.doc, "combat_rules.schema.json"))

    def test_mortar_key_must_be_a_weapon(self):                            # 3
        self.arcs["mortars"]["mortar_60"] = {"lay_half_deg": 15}
        self.assertEqual(self.check(), [f"{self.W}.mortars.mortar_60: not a weapons.csv id"])

    def test_mortar_needs_an_he_row(self):                                 # 3: a weapon with no he.weapons row
        self.arcs["mortars"]["gpmg_762"] = {"lay_half_deg": 15}
        self.assertEqual(self.check(), [
            f"{self.W}.mortars.gpmg_762: has no indirect he.weapons row (one with setup_s)"])

    def test_mortar_he_row_must_be_indirect(self):                         # 3: a direct he.weapons row
        self.arcs["mortars"]["agl_40"] = {"lay_half_deg": 15}
        self.assertEqual(self.check(), [
            f"{self.W}.mortars.agl_40: has no indirect he.weapons row (one with setup_s)"])

    def test_main_runs_the_check(self):
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["arcs"]["turrets"]["adc_mg_team"] = {"traverse_degs": 40}
            doc["arcs"]["mortars"]["agl_40"] = {"lay_half_deg": 15}
            path.write_text(json.dumps(doc), encoding="utf-8")

        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines[1:], [
            f"  - {self.W}.turrets.adc_mg_team: has mobility 'foot', not one of ['wheeled', 'tracked']",
            f"  - {self.W}.mortars.agl_40: has no indirect he.weapons row (one with setup_s)"])


class Breach(unittest.TestCase):
    """#446: cross-checks on combat_rules.json `breach` and ai.levels.*.breach_max_m (engineers.md §18), on the
    §2.1-§2.2 values as a fixture until #447 adds them to the repository; one negative test per check; exact
    error lists. Weapon and unit rows come from the shipped CSVs (no header or row is written out here)."""

    W = "combat_rules.json: breach"
    BLOCK = {"weapon": "breach_charge", "charges": 3, "reach_m": 2.5, "place_s": 15.0, "fuse_s": 15.0,
             "give_up_s": 45.0, "standoff_m": 20.0, "gap_half_cells": 1, "inner_m": 2.0, "outer_m": 8.0,
             "supp_radius_m": 25.0, "vehicle_hit_m": 1.0, "building_points": 30}
    BREACH_MAX_M = 150.0

    def setUp(self):
        self.doc = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        errors = []
        self.weapons = {w["id"]: w for w in validate.load_rows("weapons.csv", "weapons.schema.json", errors)}
        self.units = {u["id"]: u for u in validate.load_rows("units.csv", "units.schema.json", errors)}
        self.assertEqual(errors, [])
        # The fixture keeps only the keys the schema knows, so #614 can drop building_points from the schema
        # without every breach test moving first (#635).
        keys = set(validate.load_schema("combat_rules.schema.json")["properties"]["breach"]["properties"])
        self.BLOCK = {k: v for k, v in type(self).BLOCK.items() if k in keys}
        self.doc["breach"] = copy.deepcopy(self.BLOCK)
        for level in self.doc["ai"]["levels"].values():
            level["breach_max_m"] = self.BREACH_MAX_M
        self.b = self.doc["breach"]

    def check(self):
        return validate.breach_errors(self.doc, self.weapons, self.units)

    def test_spec_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_absent_block_is_not_checked(self):
        del self.doc["breach"]
        for level in self.doc["ai"]["levels"].values():
            del level["breach_max_m"]
        self.assertEqual(self.check(), [])

    def test_breach_max_m_needs_the_block(self):                           # pairing, stricter reading
        del self.doc["breach"]
        self.assertEqual(self.check(), [f"combat_rules.json: ai.levels.{n}.breach_max_m needs a breach block"
                                        for n in self.doc["ai"]["levels"]])

    def test_block_needs_breach_max_m_in_every_level(self):                # pairing, stricter reading
        self.doc["ai"]["levels"]["cautious"] = {k: v for k, v in self.doc["ai"]["levels"]["normal"].items()
                                                if k != "breach_max_m"}
        self.assertEqual(self.check(),
                         ["combat_rules.json: ai.levels.cautious has no breach_max_m (needed with a breach block)"])

    def test_weapon_must_be_a_weapons_csv_id(self):                        # 1
        self.b["weapon"] = "satchel_9999"
        self.assertEqual(self.check(), [f"{self.W}.weapon: 'satchel_9999' is not a weapons.csv id"])

    def test_weapon_must_be_kind_he(self):                                 # 1
        self.weapons["breach_charge"]["kind"] = "cannon"
        self.assertEqual(self.check(), [f"{self.W}.weapon: 'breach_charge' is kind 'cannon', not 'he'"])

    def test_weapon_must_not_be_a_he_weapons_key(self):                    # 1
        self.doc["he"]["weapons"]["breach_charge"] = copy.deepcopy(self.doc["he"]["weapons"]["mortar_81"])
        self.assertEqual(self.check(),
                         [f"{self.W}.weapon: 'breach_charge' is a he.weapons key (a breach charge has no delivery)"])

    def test_weapon_may_stay_in_not_yet(self):                             # 1, until #448
        self.doc["he"]["not_yet"] = ["breach_charge"]
        self.assertEqual(self.check(), [])

    def test_blast_radii_must_be_ordered(self):                            # 2
        msg = [f"{self.W}: needs vehicle_hit_m <= inner_m < outer_m <= supp_radius_m"]
        for key, value in (("inner_m", 8.0), ("vehicle_hit_m", 2.5), ("supp_radius_m", 7.5)):
            with self.subTest(key=key):
                self.b.update(copy.deepcopy(self.BLOCK))
                self.b[key] = value  # inner = outer; vehicle_hit > inner; supp < outer
                self.assertEqual(self.check(), msg)
        self.b.update(copy.deepcopy(self.BLOCK), vehicle_hit_m=2.0, supp_radius_m=8.0)  # the equal ends are fine
        self.assertEqual(self.check(), [])

    def test_standoff_must_clear_the_blast(self):                          # 3, strict >
        self.b["standoff_m"] = 8.0
        self.assertEqual(self.check(), [f"{self.W}.standoff_m 8.0 must be above outer_m 8.0 "
                                        "(the squad at the stand point is out of its own blast)"])

    def test_give_up_must_exceed_place(self):                              # 4, strict >
        self.b["give_up_s"] = 15.0
        self.assertEqual(self.check(), [f"{self.W}.give_up_s 15.0 must be above place_s 15.0"])

    def test_reach_must_cover_the_door_radius(self):                       # 4
        door = self.doc["garrison"]["door_radius_m"]
        self.b["reach_m"] = door
        self.assertEqual(self.check(), [])  # equal is enough
        self.b["reach_m"] = door - 0.5
        self.assertEqual(self.check(),
                         [f"{self.W}.reach_m {door - 0.5} must be at least garrison.door_radius_m {door}"])

    def test_only_engineers_carry_the_charge(self):                        # 5
        carrier = next(u for u in self.units.values() if u["class"] != validate.BREACH_CLASS)
        carrier["weapons"] = [*carrier["weapons"], "breach_charge"]
        self.assertEqual(self.check(), [f"{self.W}.weapon: unit '{carrier['id']}' carries 'breach_charge' but is "
                                        f"class '{carrier['class']}', not 'engineer'"])

    def test_shipped_charge_carriers_are_all_engineers(self):              # 5, on the repository units
        carriers = [u for u in self.units.values() if "breach_charge" in u["weapons"]]
        self.assertTrue(carriers)
        self.assertEqual({u["class"] for u in carriers}, {validate.BREACH_CLASS})

    def test_weapon_must_not_score_building_damage_twice(self):            # 7
        self.doc["building_damage"].setdefault("structure_per_hit", {})["breach_charge"] = 30
        self.assertEqual(self.check(), [f"{self.W}.weapon: 'breach_charge' is a building_damage.structure_per_hit "
                                        "key (breach.building_points already scores it)"])

    def test_no_structure_per_hit_no_double_score(self):                   # 7, #614 drops the key
        self.doc["building_damage"].pop("structure_per_hit", None)
        self.assertEqual(self.check(), [])

    def test_blast_weapons_add_the_breach_weapon(self):                    # 6
        he = set(self.doc["he"]["weapons"])
        self.assertEqual(validate.blast_weapons(self.doc), he | {"breach_charge"})
        del self.doc["breach"]
        self.assertEqual(validate.blast_weapons(self.doc), he)

    def test_schema_ranges_and_required_keys(self):
        # engineers.md §18: the schema (#447) owns types and ranges. Turns on once #447 adds a `breach` schema,
        # and pins it to the spec. Stricter readings (noted for design): counts (charges, gap_half_cells,
        # building_points, as structure_per_hit) are integers; no key outside the 13; the block itself and
        # breach_max_m in every level are required, so dropping either fails.
        schema = validate.load_schema("combat_rules.schema.json")
        if "breach" not in schema["properties"]:
            self.skipTest("no breach schema until #447")
        doc = self.doc
        # The key set comes from the schema, so #614 can drop building_points without this test moving first.
        keys = set(schema["properties"]["breach"]["properties"])
        self.assertEqual(set(schema["properties"]["breach"]["required"]), keys, "every breach key is required")
        block = {k: v for k, v in self.BLOCK.items() if k in keys}

        def errs():
            return validate.schema_errors("combat_rules.json", doc, "combat_rules.schema.json")
        self.assertEqual(errs(), [])
        bounds = {  # key: (accepted, rejected)
            "weapon": (["breach_charge"], [5, None]),
            "charges": ([1, 10], [0, 11, 1.5, "3"]),
            "reach_m": ([1, 5], [0.99, 5.01]),
            "place_s": ([1, 120], [0.99, 120.01]),
            "fuse_s": ([1, 120], [0.99, 120.01]),
            "give_up_s": ([0.01, 600], [0, 600.01]),
            "standoff_m": ([0, 100], [-0.01, 100.01]),
            "gap_half_cells": ([0, 3], [-1, 4, 1.5]),
            "inner_m": ([0], [-0.01]),
            "outer_m": ([0.01], [0]),
            "supp_radius_m": ([0], [-0.01]),
            "vehicle_hit_m": ([0], [-0.01]),
            "building_points": ([0, 1000], [-1, 1001, 30.5]),
        }
        bounds = {k: v for k, v in bounds.items() if k in keys}
        self.assertEqual(set(bounds), set(block))
        self.assertEqual(set(block), keys)
        self.assertLessEqual(set(type(self).BLOCK) - keys, {"building_points"},
                             "only building_points may leave (#614)")
        for key, (good, bad) in bounds.items():
            for value, ok in [(v, True) for v in good] + [(v, False) for v in bad]:
                with self.subTest(key=key, value=value):
                    doc["breach"] = {**block, key: value}
                    self.assertEqual(not errs(), ok)
            with self.subTest(key=key, value="(dropped)"):
                doc["breach"] = {k: v for k, v in block.items() if k != key}
                self.assertTrue(errs())
        doc["breach"] = {**block, "fuse_m": 1.0}
        self.assertTrue(errs(), "a key outside the schema's set is rejected")
        doc["breach"] = copy.deepcopy(block)
        level = doc["ai"]["levels"]["normal"]
        for value, ok in ((0, True), (2000, True), (-0.01, False), (2000.01, False), ("150", False)):
            with self.subTest(breach_max_m=value):
                level["breach_max_m"] = value
                self.assertEqual(not errs(), ok)
        del level["breach_max_m"]
        self.assertTrue(errs(), "a level without breach_max_m is rejected")
        level["breach_max_m"] = self.BREACH_MAX_M
        del doc["breach"]
        self.assertTrue(errs(), "a file without the breach block is rejected")

    def test_block_without_schema_is_a_schema_error_not_a_crash(self):
        # breach_errors reads every key unguarded: main() runs it only on a schema-valid file, so a malformed
        # block is a schema error, never a KeyError. Holds on either schema: today the top-level
        # additionalProperties: false rejects the whole block; once #447 adds a `breach` schema, it rejects
        # the missing keys.
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["breach"] = {"weapon": "breach_charge"}  # every other key missing
            path.write_text(json.dumps(doc), encoding="utf-8")

        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "Data validation FAILED:")
        errors = lines[1:]
        self.assertTrue(errors, lines)
        schema_error = re.compile(r"^  - combat_rules\.json: (breach(/\S+)?: |Additional properties .*'breach')")
        for line in errors:  # every error is a schema error about the block; none is a breach_errors line
            self.assertRegex(line, schema_error)
            self.assertNotIn(f"{self.W}.", line)

    def edit_copy(self, data: Path, rules=None, vfx=None, audio=None) -> None:
        """On a copy of data/: the spec block and breach_max_m in combat_rules.json (changed by rules(doc)), a
        permissive schema for them, and vfx.json and audio.json blasts changed by vfx(doc) and audio(doc)."""
        permit_breach_schema(data)
        for name, change in (("combat_rules.json", rules), ("vfx.json", vfx), ("audio.json", audio)):
            path = data / name
            doc = json.loads(path.read_text(encoding="utf-8"))
            if name == "combat_rules.json":
                doc["breach"] = copy.deepcopy(self.BLOCK)
                for level in doc["ai"]["levels"].values():
                    level["breach_max_m"] = self.BREACH_MAX_M
            if change is not None:
                change(doc)
            path.write_text(json.dumps(doc), encoding="utf-8")

    @staticmethod
    def add_blast(doc):
        """A breach_charge blast copied from mortar_81's (#447 sets its own, engineers.md §2.3)."""
        doc["blasts"].setdefault("breach_charge", copy.deepcopy(doc["blasts"]["mortar_81"]))

    def test_main_accepts_the_spec_block(self):
        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(lambda d: self.edit_copy(d, vfx=self.add_blast, audio=self.add_blast))
        self.assertEqual((code, lines[1:] if code else []), (0, []), lines)

    def test_main_runs_the_check(self):
        def rules(doc):
            doc["breach"]["give_up_s"] = 10.0
        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(lambda d: self.edit_copy(d, rules, self.add_blast, self.add_blast))
        self.assertEqual((code, lines[1:]), (1, [f"  - {self.W}.give_up_s 10.0 must be above place_s 15.0"]))

    def test_vfx_blasts_need_the_breach_weapon(self):                      # 6, vfx.json
        def drop(doc):
            doc["blasts"].pop("breach_charge", None)
        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(lambda d: self.edit_copy(d, vfx=drop, audio=drop))
        self.assertEqual((code, lines[1:]), (1, [
            "  - vfx.json: blasts has no entry for a combat_rules.json he weapon, breach.weapon or the grenade weapon '"
            "breach_charge'"]))

    def test_audio_blasts_need_the_breach_weapon(self):                    # 6, audio.json
        def drop(doc):
            doc["blasts"].pop("breach_charge", None)
        with mock.patch.object(validate, "load_schema", uncached_schema):
            code, lines = run_main_on_copy(lambda d: self.edit_copy(d, vfx=self.add_blast, audio=drop))
        self.assertEqual((code, lines[1:]), (1, [
            "  - audio.json: blasts has no entry for a vfx.json blasts key 'breach_charge'"]))


class Destruction(unittest.TestCase):
    """#611: cross-checks on combat_rules.json `destruction` and vfx.json `destruction` (destruction.md §3, §8.3,
    §17 item 1): one failing mutation per check, exact error lists, and the repository data clean. Check 9 (a map
    entry's `state` key) is not written: map.schema.json has no such key until the prop sim issue (#612)."""

    W = "combat_rules.json: destruction"
    M = "maps/greybox_01/map.json"

    def setUp(self):
        import map_checks
        self.mc = map_checks
        self.doc = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        self.props = json.loads((validate.DATA / "props.json").read_text(encoding="utf-8"))
        self.map = json.loads((validate.DATA / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8"))
        errors = []
        self.weapons = {w["id"]: w for w in validate.load_rows("weapons.csv", "weapons.schema.json", errors)}
        self.features = {r["id"]: r for r in validate.load_rows("features.csv", "features.schema.json", errors)}
        self.terrain = {r["class"]: r for r in
                        validate.load_complete_table("terrain.csv", "terrain.schema.json", "class", errors)[0]}
        self.assertEqual(errors, [])
        self.d = self.doc["destruction"]
        self.classes = self.d["classes"]

    def check(self, props=True, terrain=True):
        return validate.destruction_errors(self.doc, self.weapons, self.props if props else None, self.features,
                                           self.terrain if terrain else None)

    def test_repository_data_is_clean(self):
        from jsonschema import Draft202012Validator
        schema = validate.load_schema("combat_rules.schema.json")
        self.assertEqual(list(Draft202012Validator(schema).iter_errors(self.doc)), [])
        self.assertEqual(self.check(), [])
        self.assertEqual(self.mc.destruction_map_errors(self.map, "greybox_01", self.doc), [])
        vfx = json.loads((validate.DATA / "vfx.json").read_text(encoding="utf-8"))
        self.assertIn("destruction", vfx)

    def test_absent_block_checks_nothing(self):
        del self.doc["destruction"]
        self.assertEqual(self.check(), [])

    def test_1_matrix_keys_are_the_non_sam_weapons(self):
        del self.d["matrix"]["rifle_556"]
        self.d["matrix"]["manpads"] = self.d["matrix"]["rifle_545"]
        self.assertEqual(self.check(), [
            f"{self.W}.matrix has no entry for a non-sam weapons.csv id 'rifle_556'",
            f"{self.W}.matrix: 'manpads' is not a non-sam weapons.csv id"])

    def test_2_splash_keys_are_he_weapons_and_the_breach_weapon(self):
        del self.d["splash_cells"]["mortar_81"]
        del self.d["splash_cells"]["breach_charge"]
        self.d["splash_cells"]["rifle_556"] = 0
        self.assertEqual(self.check(), [
            f"{self.W}.splash_cells has no entry for a he.weapons key or breach.weapon 'breach_charge'",
            f"{self.W}.splash_cells has no entry for a he.weapons key or breach.weapon 'mortar_81'",
            f"{self.W}.splash_cells: 'rifle_556' is not a he.weapons key or breach.weapon"])

    def test_2_class_keys_follow_props_json(self):
        del self.props["props"]["bales"]
        self.assertEqual(self.check(), [
            f"{self.W}.classes: 'bales' is not a props.json polygon type or destruction class"])

    def test_3_duplicate_state_id(self):
        self.classes["shed"]["states"][2]["id"] = "holed"
        self.assertEqual(self.check(), [
            f"{self.W}.classes.shed: state id 'holed' appears twice",
            f"{self.W}.classes.shed.crush: 'flattened' must be a state of shed after state 0"])

    def test_3_points_strictly_ascend_over_the_states_that_have_them(self):
        self.classes["vehicle"]["states"][2]["points"] = 12  # equal to shot_up
        self.assertEqual(self.check(), [
            f"{self.W}.classes.vehicle.burning: points 12 must be above the previous threshold 12"])

    def test_3_a_state_without_points_does_not_break_the_order(self):
        # vehicle: parked, shot_up 12, burning 60, husk (no points), flipped, crushed: the repository is clean
        self.assertNotIn("points", self.classes["vehicle"]["states"][3])
        self.assertEqual(self.check(), [])

    def test_3_crush_and_flip_name_a_later_state_of_the_class(self):
        self.classes["vehicle"]["crush"] = "parked"
        self.classes["vehicle"]["flip"] = "holed"
        self.assertEqual(self.check(), [
            f"{self.W}.classes.vehicle.crush: 'parked' must be a state of vehicle after state 0",
            f"{self.W}.classes.vehicle.flip: 'holed' must be a state of vehicle after state 0"])

    def test_3_then_names_a_state_after_its_own(self):
        self.classes["vehicle"]["states"][2]["then"] = "shot_up"
        self.assertEqual(self.check(), [
            f"{self.W}.classes.vehicle.burning.then: 'shot_up' must be a state of vehicle after 'burning'"])

    def test_3_then_naming_no_state_is_reported(self):
        self.classes["vehicle"]["states"][2]["then"] = "ash"
        self.assertEqual(self.check(), [
            f"{self.W}.classes.vehicle.burning.then: 'ash' must be a state of vehicle after 'burning'"])

    def test_4_flip_is_only_for_vehicle(self):
        self.classes["shed"]["flip"] = "flattened"
        self.assertEqual(self.check(), [f"{self.W}.classes.shed: flip is only for vehicle"])

    def test_4_every_prop_class_and_forest_has_a_crush(self):
        for name in ("vehicle", "shed", "pile", "bales", "forest"):
            with self.subTest(name):
                saved = self.classes[name].pop("crush")
                self.assertEqual(self.check(), [f"{self.W}.classes.{name}: needs a crush state"])
                self.classes[name]["crush"] = saved

    def test_4_lines_and_ground_need_no_crush(self):
        for name in ("fence", "hedge", "wall", "ground"):
            self.assertNotIn("crush", self.classes[name])
        self.assertEqual(self.check(), [])

    def test_5_a_row_may_not_block_what_the_base_row_passes(self):
        # one case per base table: props.json (vehicle foot), features.csv (hedge tracked), terrain.csv (forest foot)
        self.classes["vehicle"]["states"][3]["row"]["mult_foot"] = 0
        self.classes["hedge"]["states"][1]["row"]["mult_tracked"] = 0
        self.classes["forest"]["states"][2]["row"]["mult_foot"] = 0
        self.assertEqual(self.check(), [
            f"{self.W}.classes.vehicle.husk.row.mult_foot: 0 blocks a class that is passable "
            f"({self.props['props']['vehicle']['mult_foot']}) as built (passability never shrinks)",
            f"{self.W}.classes.hedge.thinned.row.mult_tracked: 0 blocks a class that is passable "
            f"({self.features['hedge']['mult_tracked']}) as built (passability never shrinks)",
            f"{self.W}.classes.forest.felled.row.mult_foot: 0 blocks a class that is passable "
            f"({self.terrain['forest']['mult_foot']}) as built (passability never shrinks)"])

    def test_5_a_blocked_base_row_may_open(self):
        # shed and vehicle wheeled are 0 in props.json: a state that passes them is not a shrink
        self.assertEqual(self.props["props"]["shed"]["mult_foot"], 0)
        self.assertGreater(self.classes["shed"]["states"][2]["row"]["mult_foot"], 0)
        self.assertEqual(self.check(), [])

    def test_5_a_missing_table_skips_its_classes(self):
        self.classes["forest"]["states"][2]["row"]["mult_foot"] = 0
        self.classes["vehicle"]["states"][3]["row"]["mult_foot"] = 0
        self.assertEqual(self.check(terrain=False), [
            f"{self.W}.classes.vehicle.husk.row.mult_foot: 0 blocks a class that is passable "
            f"({self.props['props']['vehicle']['mult_foot']}) as built (passability never shrinks)"])
        self.assertEqual(len(self.check(props=False)), 1)  # forest only (props unknown: vehicle skipped)

    def test_6_holed_state_is_a_building_damage_state_below_4(self):
        for bad in (4, -1):
            with self.subTest(bad):
                self.classes["building"]["holed_state"] = bad
                self.assertEqual(self.check(), [
                    f"{self.W}.classes.building.holed_state {bad} must be a building_damage state below 4"])
        self.classes["building"]["holed_state"] = 3
        self.assertEqual(self.check(), [])

    # Check 7: a square 20 m x 20 m building (10 x 10 cells, 36 facade cells, 18 in each half) with a 19-man
    # state-3 capacity; and a 10 m x 40 m one (5 x 20 cells, 46 facade cells, split on x with the middle column
    # in neither half: 24 outside each half; split on y it would be 23).
    GARRISON = {"max_floors": 2, "floor_height_m": 3.5, "max_capacity": 19, "m2_per_soldier": 10}

    def halves_doc(self, max_capacity):
        return {"garrison": {**self.GARRISON, "max_capacity": max_capacity},
                "building_damage": {"states": [{}, {}, {}, {"floors_lost": 0, "capacity_pct": 100}]}}

    def one_building(self, w_m, h_m, height_m=3.5):
        building = {"id": "b", "type": "building", "height_m": height_m,
                    "polygon": [[0, 0], [w_m, 0], [w_m, h_m], [0, h_m]]}
        return {"size_m": 100, "default_terrain": "open", "terrain": [], "features": [building]}

    def test_7_halves_square_building(self):
        m = self.one_building(20, 20)
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.halves_doc(18)), [])
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.halves_doc(19)), [
            "maps/t/map.json: building 'b': 18 facade cells outside the low half < state-3 capacity 19 "
            "(the half that falls must leave room)",
            "maps/t/map.json: building 'b': 18 facade cells outside the high half < state-3 capacity 19 "
            "(the half that falls must leave room)"])

    def test_7_halves_split_across_the_long_side_and_skip_the_middle(self):
        m = self.one_building(10, 40)
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.halves_doc(24)), [])
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.halves_doc(25)), [
            "maps/t/map.json: building 'b': 24 facade cells outside the low half < state-3 capacity 25 "
            "(the half that falls must leave room)",
            "maps/t/map.json: building 'b': 24 facade cells outside the high half < state-3 capacity 25 "
            "(the half that falls must leave room)"])

    def test_7_state_3_floors_and_capacity_come_from_building_damage(self):
        m = self.one_building(20, 20, height_m=7)  # two floors: 100 cells x 4 x 2 / 10 = 80 intact
        doc = self.halves_doc(100)
        doc["building_damage"]["states"][3]["capacity_pct"] = 40   # no cap: 32 men, above the 18 left
        self.assertEqual(len(self.mc.destruction_map_errors(m, "t", doc)), 2)
        doc["building_damage"]["states"][3]["floors_cap"] = 1      # one floor: 16 men
        self.assertEqual(self.mc.destruction_map_errors(m, "t", doc), [])
        del doc["building_damage"]["states"][3]["floors_cap"]
        doc["building_damage"]["states"][3]["floors_lost"] = 1     # floors_lost 1: also one floor
        self.assertEqual(self.mc.destruction_map_errors(m, "t", doc), [])

    def test_7_repository_map_is_checked_through_main(self):
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["garrison"]["m2_per_soldier"] = 4
            doc["garrison"]["max_capacity"] = 100
            doc["building_damage"]["states"][3]["capacity_pct"] = 100
            path.write_text(json.dumps(doc), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertTrue(any("state-3 capacity" in line for line in lines), lines)

    # Check 8: map caps, on exact counts either side of the limit.
    def cap_map(self, polygon_props=0, hedge_cells=0):
        size = 2 * (self.mc.MAX_LINE_CELLS + 10)
        features = [{"id": f"p{i}", "type": "shed", "asset": "x", "polygon": [[0, 0], [2, 0], [2, 2], [0, 2]]}
                    for i in range(polygon_props)]
        if hedge_cells:
            features.append({"id": "h", "type": "hedge", "line": [[0, 1], [2 * hedge_cells - 1, 1]]})
        return {"size_m": size, "default_terrain": "open", "terrain": [], "features": features}

    def test_8_polygon_props_cap(self):
        n = self.mc.MAX_POLYGON_PROPS
        self.assertEqual(self.mc.destruction_map_errors(self.cap_map(polygon_props=n), "t", self.doc), [])
        self.assertEqual(self.mc.destruction_map_errors(self.cap_map(polygon_props=n + 1), "t", self.doc),
                         [f"maps/t/map.json: {n + 1} polygon props, at most {n}"])

    def test_8_line_cells_cap_counts_the_cells_of_fence_hedge_and_wall(self):
        n = self.mc.MAX_LINE_CELLS
        self.assertEqual(self.mc.destruction_map_errors(self.cap_map(hedge_cells=n), "t", self.doc), [])
        self.assertEqual(self.mc.destruction_map_errors(self.cap_map(hedge_cells=n + 1), "t", self.doc),
                         [f"maps/t/map.json: {n + 1} fence, hedge and wall cells, at most {n}"])

    def test_8_a_line_prop_is_not_a_polygon_prop(self):
        m = self.cap_map(polygon_props=self.mc.MAX_POLYGON_PROPS)
        m["features"].append({"id": "f", "type": "fence", "asset": "x", "line": [[0, 1], [10, 1]]})
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.doc), [])

    # Check 9: a prop entry's state.
    def state_map(self, state):
        prop = {"id": "car", "type": "vehicle", "asset": "x", "state": state,
                "polygon": [[0, 0], [2, 0], [2, 2], [0, 2]]}
        return {"size_m": 100, "default_terrain": "open", "terrain": [], "features": [prop]}

    def test_9_prop_state_must_be_a_state_of_its_class(self):
        m = self.state_map("husk")
        self.assertIn("husk", [st["id"] for st in self.classes["vehicle"]["states"]])
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.doc), [])
        m = self.state_map("nonsense")
        self.assertEqual(self.mc.destruction_map_errors(m, "t", self.doc), [
            "maps/t/map.json: prop 'car' state 'nonsense' is not a state of destruction class 'vehicle'"])

    def test_9_prop_state_must_not_be_timed(self):
        timed = next(st["id"] for st in self.classes["vehicle"]["states"] if "lasts_s" in st)
        self.assertEqual(self.mc.destruction_map_errors(self.state_map(timed), "t", self.doc), [
            f"maps/t/map.json: prop 'car' state '{timed}' has lasts_s (a timed state cannot be a placed state)"])

    def test_10_vfx_needs_a_destruction_block(self):
        vfx = json.loads((validate.DATA / "vfx.json").read_text(encoding="utf-8"))
        errors = []
        features = {r["id"] for r in validate.load_rows("features.csv", "features.schema.json", errors)}
        surfaces = set(validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"]) | features
        args = (set(self.weapons), surfaces, validate.blast_weapons(self.doc),
                set(self.doc["smoke"]["sources"]) | set(self.doc["smoke"]["shells"]),
                {f["id"] for f in json.loads(
                    (validate.DATA / "factions.json").read_text(encoding="utf-8"))["factions"]},
                validate.optional_blast_weapons(self.doc))
        self.assertEqual(validate.vfx_errors(vfx, *args), [])
        del vfx["destruction"]
        self.assertEqual(validate.vfx_errors(vfx, *args), ["vfx.json: no destruction block (destruction.md §16)"])

    def test_main_reports_a_matrix_gap(self):
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            del doc["destruction"]["matrix"]["rifle_556"]
            path.write_text(json.dumps(doc), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn(f"  - {self.W}.matrix has no entry for a non-sam weapons.csv id 'rifle_556'", lines)


    # Check 10 (#617): the optional lone-tree class.
    TREE = {"states": [{"id": "standing"}, {"id": "stripped", "points": 20},
                       {"id": "snapped", "points": 40,
                        "row": {"mult_foot": 2.0, "mult_wheeled": 0, "mult_tracked": 1.5}},
                       {"id": "felled", "points": 80,
                        "row": {"mult_foot": 2.0, "mult_wheeled": 0, "mult_tracked": 1.5}}],
            "crush": "felled"}

    def test_10_tree_class_is_optional_and_accepted(self):
        self.classes.pop("tree", None)  # the shipped class (#617) or none: the check must accept either
        self.assertEqual(self.check(), [])
        self.classes["tree"] = copy.deepcopy(self.TREE)
        self.assertEqual(self.check(), [])

    def test_10_tree_class_needs_crush(self):
        self.classes["tree"] = copy.deepcopy(self.TREE)
        del self.classes["tree"]["crush"]
        self.assertEqual(self.check(), [f"{self.W}.classes.tree: needs a crush state"])

    def test_10_tree_rows_close_only_wheels(self):
        self.classes["tree"] = copy.deepcopy(self.TREE)
        self.classes["tree"]["states"][2]["row"]["mult_foot"] = 0
        self.classes["tree"]["states"][3]["row"]["mult_tracked"] = 0
        self.assertEqual(self.check(), [
            f"{self.W}.classes.tree.snapped.row.mult_foot: 0 blocks a lone tree's cell (only mult_wheeled may be 0)",
            f"{self.W}.classes.tree.felled.row.mult_tracked: 0 blocks a lone tree's cell (only mult_wheeled may be 0)"])


class DestructionV2(unittest.TestCase):
    """#847: cross-checks on combat_rules.json `destruction_v2` (destruction-v2.md §15 item 1), on the #833 values as
    a fixture until the data branch lands it; one rejected sample per check; exact error lists. Weapon and unit rows
    come from the shipped CSVs."""

    W = "combat_rules.json: destruction_v2"
    BLOCK = {
        "section": {"holed_points": 8, "breached_points": 40, "holed_state": 2, "breached_state": 3,
                    "breach_kill": 0.25, "breach_supp": 30, "breach_door_interval_mult": 0.5},
        "roof": {"holed_points": 8, "open_points": 24, "intact_burst_mult": 0.5},
        "floors": {"collapse_pct": 50, "between_mult": 0.3, "collapse_kill": 0.1, "collapse_supp": 30},
        "grenade": {"weapon": "frag_grenade", "carriers": ["infantry", "engineer"], "per_squad": 4,
                    "min_range_m": 10, "throw_range_m": 25, "max_floor": 1, "in_window": [0.7, 0.4], "delay_s": 2,
                    "cooldown_s": 10, "inner_m": 3, "outer_m": 10, "supp_radius_m": 15, "room_exposure": 0.9,
                    "out_offset_m": 0.5},
        "ram": {"classes": ["mbt"], "max_wall_cm": 40, "points": 40, "half_bays": 1, "upper_pct": 50,
                "reach_m": 1.5},
        "ground": {"crater_cm": {"crater": -30, "crater_large": -100},
                   "spill": {"cm": 40, "cover": "light", "concealment": 0.2, "mult_foot": 1.5, "mult_wheeled": 2.0,
                             "mult_tracked": 1.2}},
        "ruts": {"pass_points": {"wheeled": 10, "tracked": 15},
                 "terrain_pct": {"open": 60, "road": 0, "track": 40, "field": 100, "forest": 60, "urban": 0,
                                 "marsh": 150, "water": 0},
                 "wetness_pct": {"dry": 25, "wet": 100, "frozen": 0}, "max_cells": 65536,
                 "states": [{"id": "none"},
                            {"id": "rutted", "points": 30, "cm": -10, "mult_foot": 1.0, "mult_wheeled": 1.3,
                             "mult_tracked": 1.0},
                            {"id": "churned", "points": 120, "cm": -25, "mult_foot": 1.2, "mult_wheeled": 2.0,
                             "mult_tracked": 1.1}]}}

    def setUp(self):
        self.doc = json.loads((validate.DATA / "combat_rules.json").read_text(encoding="utf-8"))
        errors = []
        self.weapons = {w["id"]: w for w in validate.load_rows("weapons.csv", "weapons.schema.json", errors)}
        self.units = {u["id"]: u for u in validate.load_rows("units.csv", "units.schema.json", errors)}
        self.assertEqual(errors, [])
        # Once #850 lands, the real frag_grenade row is kind he; tests that need another shape assign their own.
        if "frag_grenade" in self.weapons:
            self.assertEqual(self.weapons["frag_grenade"]["kind"], "he")
        self.doc["destruction_v2"] = copy.deepcopy(self.BLOCK)
        self.v = self.doc["destruction_v2"]

    def check(self):
        return validate.destruction_v2_errors(
            self.doc, self.weapons, self.units,
            validate.load_schema("units.schema.json")["properties"]["class"]["enum"],
            validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"])

    def test_spec_block_is_clean(self):
        self.assertEqual(self.check(), [])

    def test_block_is_optional(self):                                                     # 8
        del self.doc["destruction_v2"]
        self.assertEqual(self.check(), [])

    def test_section_and_roof_thresholds(self):                                            # 1
        self.v["section"]["holed_points"] = 40
        self.v["section"]["holed_state"] = 4
        self.v["roof"]["open_points"] = 8
        self.assertEqual(self.check(), [
            f"{self.W}.section.holed_points 40 must be below breached_points 40",
            f"{self.W}.section.holed_state 4 must not be above breached_state 3",
            f"{self.W}.roof.holed_points 8 must be below open_points 8"])

    def test_grenade_ranges_and_floors(self):                                              # 2
        g = self.v["grenade"]
        g["min_range_m"], g["inner_m"], g["in_window"] = 25, 10, [0.7]
        self.assertEqual(self.check(), [
            f"{self.W}.grenade.min_range_m 25 must be below throw_range_m 25",
            f"{self.W}.grenade.inner_m 10 must be below outer_m 10",
            f"{self.W}.grenade.in_window has 1 entries, needs max_floor + 1 = 2 (one per floor from the ground floor)"])
        g["in_window"] = [0.7, 0.4, 0.2, 0.1]
        g["max_floor"] = self.doc["garrison"]["max_floors"]
        self.assertEqual(self.check()[2:], [
            f"{self.W}.grenade.max_floor {g['max_floor']} must be below garrison.max_floors {g['max_floor']}"])

    def test_grenade_weapon_when_its_row_exists(self):                                     # 3
        # Without a destruction block there is no matrix to check: the matrix half is skipped, not failed.
        self.weapons["frag_grenade"] = dict(self.weapons["mortar_81"], id="frag_grenade")
        del self.doc["destruction"]
        self.assertEqual(self.check(), [])
        self.setUp()
        self.weapons["frag_grenade"] = dict(self.weapons["rifle_556"], id="frag_grenade")
        self.doc["destruction"]["matrix"].pop("frag_grenade", None)  # the real data has its row (#850)
        self.assertEqual(self.check(), [
            f"{self.W}.grenade.weapon: 'frag_grenade' is kind 'small_arms', not 'he'",
            f"{self.W}.grenade.weapon: 'frag_grenade' has no destruction.matrix row"])
        self.weapons["frag_grenade"]["kind"] = "he"
        matrix = self.doc["destruction"]["matrix"]
        matrix["frag_grenade"] = copy.deepcopy(matrix["mortar_81"])
        self.assertEqual(self.check(), [])

    def test_ram_classes(self):                                                            # 4
        self.v["ram"]["classes"] = ["mbt", "tank", "truck"]
        trucks = sorted(uid for uid, u in self.units.items() if u.get("class") == "truck")
        self.assertTrue(trucks)
        self.assertEqual(self.check(), [f"{self.W}.ram.classes: 'tank' is not a units.csv class"] + [
            f"{self.W}.ram.classes: 'truck' unit '{uid}' has mobility '{self.units[uid]['mobility']}', not 'tracked'"
            for uid in trucks])

    def test_crater_depths_name_the_ground_states(self):                                   # 5
        self.v["ground"]["crater_cm"] = {"crater": -30, "pit": -60}
        self.assertEqual(self.check(), [
            f"{self.W}.ground.crater_cm has no entry for a destruction.classes.ground state after the first "
            "'crater_large'",
            f"{self.W}.ground.crater_cm: 'pit' is not a destruction.classes.ground state after the first"])
        self.v["ground"]["crater_cm"]["none"] = 0
        self.assertIn(f"{self.W}.ground.crater_cm: 'none' is not a destruction.classes.ground state after the first",
                      self.check())

    def test_rut_terrain_and_thresholds(self):                                             # 6
        del self.v["ruts"]["terrain_pct"]["marsh"]
        self.v["ruts"]["terrain_pct"]["swamp"] = 150
        self.v["ruts"]["states"][2]["points"] = 30
        self.assertEqual(self.check(), [
            f"{self.W}.ruts.terrain_pct has no entry for a terrain.csv class 'marsh'",
            f"{self.W}.ruts.terrain_pct: 'swamp' is not a terrain.csv class",
            f"{self.W}.ruts.states.churned: points 30 must be above the previous threshold 30"])

    def test_overlays_never_block(self):                                                   # 7
        self.v["ground"]["spill"]["mult_wheeled"] = 0
        self.v["ruts"]["states"][1]["mult_foot"] = 0
        self.assertEqual(self.check(), [
            f"{self.W}.ground.spill.mult_wheeled: 0 blocks the cell (passability never shrinks)",
            f"{self.W}.ruts.states.rutted.mult_foot: 0 blocks the cell (passability never shrinks)"])


class Trees(unittest.TestCase):
    """#617: map_checks.tree_map_errors on a map's `trees` array (lone trees), against the repository
    dressing.json; one failing mutation per rule, exact error lists."""

    M = "maps/t/map.json"

    def setUp(self):
        import map_checks
        self.mc = map_checks
        self.dressing = json.loads((validate.DATA / "maps" / "greybox_01" / "dressing.json").read_text(encoding="utf-8"))
        self.asset = "tree_birch"
        lo, hi = self.dressing["assets"][self.asset]["height_m"]
        self.lo, self.hi = lo, hi
        self.map = {"size_m": 100, "default_terrain": "open",
                    "terrain": [{"id": "rd", "class": "road", "polygon": [[0, 40], [100, 40], [100, 50], [0, 50]]}],
                    "relief": [],
                    "features": [{"id": "h", "type": "hedge", "line": [[0, 81], [99, 81]]}],
                    "trees": [{"id": "t1", "at": [10.5, 10.5], "height_m": lo, "asset": self.asset},
                              {"id": "t2", "at": [99.9, 0], "height_m": hi, "asset": self.asset}]}

    def check(self, d="repo"):
        return self.mc.tree_map_errors(self.map, "t", self.dressing if d == "repo" else d)

    def test_valid_trees_are_clean(self):
        self.assertEqual(self.check(), [])

    def test_repository_map_is_clean(self):
        m = json.loads((validate.DATA / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8"))
        self.assertEqual(self.mc.tree_map_errors(m, "greybox_01", self.dressing), [])

    def test_no_dressing(self):
        self.assertEqual(self.check(None), [f"{self.M}: 2 trees name assets, but there is no dressing.json"])

    def test_ids_unique_and_not_other_ids(self):
        self.map["trees"][1]["id"] = "t1"
        self.map["trees"].append({"id": "rd", "at": [20.0, 20.0], "height_m": self.lo, "asset": self.asset})
        self.assertEqual(self.check(), [f"{self.M}: tree 't1': id appears more than once among trees",
                                        f"{self.M}: tree 'rd': id is also a terrain, relief or feature id"])

    def test_at_inside_the_map(self):
        self.map["trees"][1]["at"] = [100, 0]
        self.assertEqual(self.check(), [f"{self.M}: tree 't2': at (100, 0) is outside [0, 100)"])

    def test_asset_is_a_tree_asset(self):
        bulky = next(k for k, a in self.dressing["assets"].items() if "crown_radius_m" not in a)
        self.map["trees"][0]["asset"] = bulky
        self.map["trees"][1]["asset"] = "nope"
        self.assertEqual(self.check(), [
            f"{self.M}: tree 't1': asset '{bulky}' is not a tree asset of dressing.json (needs crown_radius_m)",
            f"{self.M}: tree 't2': asset 'nope' is not a tree asset of dressing.json (needs crown_radius_m)"])

    def test_height_inside_asset_range(self):
        self.map["trees"][0]["height_m"] = self.lo - 0.1
        self.map["trees"][1]["height_m"] = self.hi + 0.1
        self.assertEqual(self.check(), [
            f"{self.M}: tree 't1': height_m {self.lo - 0.1} is outside asset '{self.asset}' height_m [{self.lo}, {self.hi}]",
            f"{self.M}: tree 't2': height_m {self.hi + 0.1} is outside asset '{self.asset}' height_m [{self.lo}, {self.hi}]"])

    def test_cell_not_feature_or_banned_terrain_or_taken(self):
        self.map["trees"] = [
            {"id": "a", "at": [10.0, 81.0], "height_m": self.lo, "asset": self.asset},   # hedge cell (5, 40)
            {"id": "b", "at": [10.0, 44.0], "height_m": self.lo, "asset": self.asset},   # road cell (5, 22)
            {"id": "c", "at": [30.0, 30.0], "height_m": self.lo, "asset": self.asset},
            {"id": "d", "at": [31.9, 31.9], "height_m": self.lo, "asset": self.asset}]   # same cell (15, 15)
        self.assertEqual(self.check(), [
            f"{self.M}: tree 'a': cell (5, 40) is a cell of feature 'h'",
            f"{self.M}: tree 'b': cell (5, 22) is road terrain",
            f"{self.M}: tree 'd': cell (15, 15) already holds tree 'c'"])

    def test_forest_and_water_and_track_are_banned(self):
        for cls in ("forest", "water", "track"):
            with self.subTest(cls=cls):
                self.map["terrain"][0]["class"] = cls
                self.map["trees"][0]["at"] = [10.0, 44.0]
                self.assertEqual(self.check(), [f"{self.M}: tree 't1': cell (5, 22) is {cls} terrain"])

    def test_cap(self):
        n = self.mc.MAX_TREES
        self.map = {"size_m": 128, "default_terrain": "open", "terrain": [], "relief": [], "features": []}
        trees = [{"id": f"t{i}", "at": [2 * (i % 64) + 1, 2 * (i // 64) + 1], "height_m": self.lo,
                  "asset": self.asset} for i in range(n + 1)]
        self.map["trees"] = trees[:n]
        self.assertEqual(self.check(), [])
        self.map["trees"] = trees
        self.assertEqual(self.check(), [f"{self.M}: {n + 1} trees, at most {n}"])

    def test_main_runs_the_check(self):
        # load_schema caches by name: clear it so main() reads the copy's map schema (which allows `trees`
        # until #617 ships it), and again afterwards so no later test sees the copy's schema.
        validate.load_schema.cache_clear()
        self.addCleanup(validate.load_schema.cache_clear)

        def edit(data):
            sp = data / "schema" / "map.schema.json"
            schema = json.loads(sp.read_text(encoding="utf-8"))
            schema["properties"]["trees"] = {"type": "array"}
            sp.write_text(json.dumps(schema), encoding="utf-8")
            mp = data / "maps" / "greybox_01" / "map.json"
            m = json.loads(mp.read_text(encoding="utf-8"))
            m["trees"] = [{"id": "lone_1", "at": [5.0, 5.0], "height_m": 1, "asset": "nope"}]
            mp.write_text(json.dumps(m), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn("  - maps/greybox_01/map.json: tree 'lone_1': asset 'nope' is not a tree asset of "
                      "dressing.json (needs crown_radius_m)", lines)


class Constructions(unittest.TestCase):
    """#711: data/constructions.json and its cross-file checks (construction.md §11 item 1), exact error lists."""

    C = "constructions.json"
    M = "maps/greybox_01/map.json: building"
    D = "maps/greybox_01/dressing.json"

    def setUp(self):
        import map_checks
        self.mc = map_checks
        data = Path(__file__).resolve().parents[2] / "data"
        self.con = json.loads((data / "constructions.json").read_text(encoding="utf-8"))
        self.map = json.loads((data / "maps" / "greybox_01" / "map.json").read_text(encoding="utf-8"))
        self.d = json.loads((data / "maps" / "greybox_01" / "dressing.json").read_text(encoding="utf-8"))
        self.rules = json.loads((data / "combat_rules.json").read_text(encoding="utf-8"))

    def building(self, bid):
        return next(f for f in self.map["features"] if f["id"] == bid)

    def part(self, bid, name):
        b = next(b for b in self.d["buildings"] if b["id"] == bid)
        return next(p for p in b["parts"] if p["name"] == name)

    def file_check(self):
        return validate.constructions_errors(self.con)

    def map_check(self):
        return self.mc.construction_map_errors(self.map, "greybox_01", self.con)

    def dressing_check(self):
        return self.mc.construction_dressing_errors(self.d, "greybox_01", self.con)

    def test_repository_data_is_clean(self):                               # accepting case, every check
        self.assertEqual(self.file_check(), [])
        self.assertEqual(self.map_check(), [])
        self.assertEqual(self.dressing_check(), [])
        self.assertEqual(validate.building_damage_errors(self.rules), [])

    def test_repository_file_is_schema_valid(self):                        # 1
        self.assertEqual(validate.schema_errors(self.C, self.con, "constructions.schema.json"), [])

    def test_schema_error_is_reported_and_cross_checks_wait(self):         # 1
        def edit(data):
            doc = json.loads((data / self.C).read_text(encoding="utf-8"))
            del doc["aim_height_m"]
            doc["defaults"]["house"]["walls"] = "no_such_wall"  # not reported: the file's keys are unknown
            (data / self.C).write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(run_main_on_copy(edit), (1, [
            "Data validation FAILED:", f"  - {self.C}: 'aim_height_m' is a required property"]))

    def test_main_reports_a_map_entry_naming_an_unknown_wall(self):        # 1, wiring of 3
        def edit(data):
            path = data / "maps" / "greybox_01" / "map.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            next(f for f in doc["features"] if f["id"] == "farmhouse")["construction"]["walls"] = "no_such_wall"
            path.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(run_main_on_copy(edit), (1, [
            "Data validation FAILED:",
            f"  - {self.M} 'farmhouse': construction.walls: 'no_such_wall' is not a walls key in {self.C}"]))

    def test_main_reports_a_part_naming_an_unknown_roof(self):            # wiring of 6
        def edit(data):
            path = data / "maps" / "greybox_01" / "dressing.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            next(b for b in doc["buildings"] if b["id"] == "village_shop")["parts"][1]["construction"]["roof"] = "thatch"
            path.write_text(json.dumps(doc), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual((code, lines), (1, [
            "Data validation FAILED:",
            f"  - {self.D}: building 'village_shop': part 'store': construction.roof: 'thatch' "
            f"is not a roofs key in {self.C}"]))

    def test_main_reports_a_state_block_pen_off_the_garrison_row(self):   # wiring of 7
        def edit(data):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["building_damage"]["states"][2]["cover"]["block_pen"] = 3
            path.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(run_main_on_copy(edit), (1, [
            "Data validation FAILED:",
            "  - combat_rules.json: building_damage.states.structural.cover: block_pen 3 must equal "
            "garrison.cover.block_pen 2 (construction.md §5.2: the wall sets block_pen)"]))

    def test_each_material_key_needs_its_layer(self):                      # 2
        self.con["walls"]["brick_380"]["structure"] = "lime_render"
        self.con["walls"]["boards_on_frame"]["frame"] = "brick"
        self.con["roofs"]["pantile_on_timber"]["covering"] = "brick"
        self.con["roofs"]["felt_on_slab"]["structure"] = "glass"
        self.con["floors"]["rc_slab"]["structure"] = "clay_pantile"
        self.con["openings"]["timber_door"]["material"] = "timber_frame"
        self.assertEqual(self.file_check(), [
            f"{self.C}: walls.brick_380.structure: 'lime_render' is a material of layer 'skin', needs 'structure'",
            f"{self.C}: walls.boards_on_frame.frame: 'brick' is a material of layer 'structure', needs 'frame'",
            f"{self.C}: roofs.pantile_on_timber.covering: 'brick' is a material of layer 'structure', "
            "needs 'covering'",
            f"{self.C}: roofs.felt_on_slab.structure: 'glass' is a material of layer 'glazing', "
            "needs 'frame' or 'structure'",
            f"{self.C}: floors.rc_slab.structure: 'clay_pantile' is a material of layer 'covering', "
            "needs 'frame' or 'structure'",
            f"{self.C}: openings.timber_door.material: 'timber_frame' is a material of layer 'frame', "
            "needs 'glazing' or 'structure' or 'covering'"])

    def test_main_reports_a_wrong_layer_in_the_file(self):                 # wiring of 2
        def edit(data):
            doc = json.loads((data / self.C).read_text(encoding="utf-8"))
            doc["roofs"]["felt_on_slab"]["covering"] = "brick"
            (data / self.C).write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(run_main_on_copy(edit), (1, [
            "Data validation FAILED:",
            f"  - {self.C}: roofs.felt_on_slab.covering: 'brick' is a material of layer 'structure', "
            "needs 'covering'"]))

    def test_unknown_material_is_named(self):                              # 2
        self.con["walls"]["brick_380"]["structure"] = "adobe"
        self.con["walls"]["boards_on_frame"]["frame"] = "bamboo"
        self.con["roofs"]["felt_on_slab"]["covering"] = "thatch"
        self.con["floors"]["timber_joists"]["structure"] = "stone"
        self.con["openings"]["barn_door"]["material"] = "oak"
        self.assertEqual(self.file_check(), [
            f"{self.C}: walls.brick_380.structure: 'adobe' is not a materials key",
            f"{self.C}: walls.boards_on_frame.frame: 'bamboo' is not a materials key",
            f"{self.C}: roofs.felt_on_slab.covering: 'thatch' is not a materials key",
            f"{self.C}: floors.timber_joists.structure: 'stone' is not a materials key",
            f"{self.C}: openings.barn_door.material: 'oak' is not a materials key"])

    def test_wall_frame_may_be_absent(self):                               # 2, optional key
        self.assertNotIn("frame", self.con["walls"]["brick_380"])
        self.assertEqual(self.file_check(), [])

    def test_map_entry_names_existing_records(self):                       # 3
        c = self.building("farm_barn")["construction"]
        c.update(walls="brick_999", upper_walls="boards_999", roof="tin", floors="marble", openings=["barn_door", "portcullis"])
        self.assertEqual(self.map_check(), [
            f"{self.M} 'farm_barn': construction.walls: 'brick_999' is not a walls key in {self.C}",
            f"{self.M} 'farm_barn': construction.upper_walls: 'boards_999' is not a walls key in {self.C}",
            f"{self.M} 'farm_barn': construction.roof: 'tin' is not a roofs key in {self.C}",
            f"{self.M} 'farm_barn': construction.floors: 'marble' is not a floors key in {self.C}",
            f"{self.M} 'farm_barn': construction.openings[1]: 'portcullis' is not an openings key in {self.C}"])

    def test_skins_are_materials_of_layer_skin(self):                      # 3
        self.building("farmhouse")["construction"]["skin"] = "brick"
        self.building("farm_shed")["construction"]["upper_skin"] = "paint"
        self.assertEqual(self.map_check(), [
            f"{self.M} 'farmhouse': construction.skin: 'brick' is a material of layer 'structure', not 'skin'",
            f"{self.M} 'farm_shed': construction.upper_skin: 'paint' is not a materials key in {self.C}"])

    def test_defaults_name_existing_records(self):                         # 3
        d = self.con["defaults"]
        d["house"].update(walls="brick_999", skin="brick")
        d["shop"].update(roof="tin", floors="marble", openings=["portcullis"])
        d["barn"].update(upper_walls="boards_999")
        d["shed"]["skin"] = "paint"
        self.assertEqual(self.file_check(), [
            f"{self.C}: defaults.house.walls: 'brick_999' is not a walls key in {self.C}",
            f"{self.C}: defaults.house.skin: 'brick' is a material of layer 'structure', not 'skin'",
            f"{self.C}: defaults.shop.roof: 'tin' is not a roofs key in {self.C}",
            f"{self.C}: defaults.shop.floors: 'marble' is not a floors key in {self.C}",
            f"{self.C}: defaults.shop.openings[0]: 'portcullis' is not an openings key in {self.C}",
            f"{self.C}: defaults.barn.upper_walls: 'boards_999' is not a walls key in {self.C}",
            f"{self.C}: defaults.shed.skin: 'paint' is not a materials key in {self.C}"])

    def test_building_walls_need_a_sim_block(self):                        # 4
        self.assertNotIn("sim", self.con["walls"]["fieldstone_600"])
        self.building("village_house_1")["construction"]["walls"] = "fieldstone_600"
        self.building("farm_barn")["construction"]["upper_walls"] = "concrete_panel_160"
        self.assertEqual(self.map_check(), [
            f"{self.M} 'farm_barn': construction.upper_walls: wall 'concrete_panel_160' has no sim block "
            "(a building's wall needs one)",
            f"{self.M} 'village_house_1': construction.walls: wall 'fieldstone_600' has no sim block "
            "(a building's wall needs one)"])

    def test_default_walls_need_a_sim_block(self):                         # 4
        self.con["defaults"]["house"]["walls"] = "fieldstone_600"
        self.con["defaults"]["barn"]["upper_walls"] = "timber_pickets"
        self.assertEqual(self.file_check(), [
            f"{self.C}: defaults.house.walls: wall 'fieldstone_600' has no sim block (a building's wall needs one)",
            f"{self.C}: defaults.barn.upper_walls: wall 'timber_pickets' has no sim block (a building's wall needs one)"])

    def test_unknown_wall_is_check_3_not_check_4(self):                    # 4
        self.building("farmhouse")["construction"]["walls"] = "no_such_wall"
        self.assertEqual(self.map_check(),
                         [f"{self.M} 'farmhouse': construction.walls: 'no_such_wall' is not a walls key in {self.C}"])

    def test_upper_from_m_must_be_below_height(self):                      # 5
        c = self.building("farmhouse")["construction"]                     # a 9 m house
        c.update(upper_walls="boards_on_frame", upper_from_m=8.9)
        self.assertEqual(self.map_check(), [])
        c["upper_from_m"] = 9
        self.assertEqual(self.map_check(), [f"{self.M} 'farmhouse': construction.upper_from_m 9 must be below height_m 9"])
        c["upper_from_m"] = 12
        self.assertEqual(self.map_check(), [f"{self.M} 'farmhouse': construction.upper_from_m 12 must be below height_m 9"])

    def test_upper_from_m_of_a_default_is_checked_against_each_building_on_it(self):  # 5
        del self.building("village_cottage")["construction"]               # a 6 m house on defaults.house
        self.con["defaults"]["house"].update(upper_walls="boards_on_frame", upper_from_m=7)
        self.assertEqual(self.map_check(), [
            f"{self.M} 'village_cottage': construction.upper_from_m 7 must be below height_m 6"])

    def test_part_override_names_existing_records(self):                   # 6
        self.part("farmhouse", "wing")["construction"] = {"roof": "thatch", "skin": "brick", "floors": "marble"}
        self.part("village_shop", "shop")["construction"] = {"walls": "brick_999", "openings": ["portcullis"]}
        self.assertEqual(self.dressing_check(), [
            f"{self.D}: building 'farmhouse': part 'wing': construction.roof: 'thatch' is not a roofs key in {self.C}",
            f"{self.D}: building 'farmhouse': part 'wing': construction.floors: 'marble' is not a floors key in {self.C}",
            f"{self.D}: building 'farmhouse': part 'wing': construction.skin: 'brick' is a material of layer "
            "'structure', not 'skin'",
            f"{self.D}: building 'village_shop': part 'shop': construction.walls: 'brick_999' is not a walls key "
            f"in {self.C}",
            f"{self.D}: building 'village_shop': part 'shop': construction.openings[0]: 'portcullis' is not an "
            f"openings key in {self.C}"])

    def test_part_override_does_not_repeat_its_buildings_errors(self):     # 6
        self.building("farmhouse")["construction"]["roof"] = "thatch"      # the building's own error: check 3
        self.part("farmhouse", "wing")["construction"] = {"walls": "brick_380"}
        self.assertEqual(self.dressing_check(), [])
        self.assertEqual(self.map_check(),
                         [f"{self.M} 'farmhouse': construction.roof: 'thatch' is not a roofs key in {self.C}"])

    def test_part_override_may_name_a_wall_without_sim(self):              # 6: parts are art only
        self.part("farmhouse", "wing")["construction"] = {"walls": "fieldstone_600"}
        self.assertEqual(self.dressing_check(), [])

    def test_asset_construction_names_existing_records(self):              # 6
        self.d["assets"]["garden_shed"]["construction"].update(walls="planks", skin="brick")
        self.d["assets"]["fence_garden"]["construction"]["walls"] = "railings"
        self.assertEqual(self.dressing_check(), [
            f"{self.D}: asset 'garden_shed': construction.walls: 'planks' is not a walls key in {self.C}",
            f"{self.D}: asset 'garden_shed': construction.skin: 'brick' is a material of layer 'structure', "
            "not 'skin'",
            f"{self.D}: asset 'fence_garden': construction.walls: 'railings' is not a walls key in {self.C}"])

    def test_state_cover_block_pen_equals_the_garrison_row(self):          # 7
        states = self.rules["building_damage"]["states"]
        with_cover = [st for st in states if "cover" in st]
        self.assertEqual(len(with_cover), 2)                               # states without a cover row are fine
        with_cover[0]["cover"]["block_pen"] = 3
        with_cover[1]["cover"]["block_pen"] = 1
        self.assertEqual(validate.building_damage_errors(self.rules), [
            "combat_rules.json: building_damage.states.structural.cover: block_pen 3 must equal "
            "garrison.cover.block_pen 2 (construction.md §5.2: the wall sets block_pen)",
            "combat_rules.json: building_damage.states.partial_collapse.cover: block_pen 1 must equal "
            "garrison.cover.block_pen 2 (construction.md §5.2: the wall sets block_pen)"])

    def test_garrison_block_pen_change_moves_the_expected_value(self):     # 7
        self.rules["garrison"]["cover"]["block_pen"] = 3
        self.assertEqual(len(validate.building_damage_errors(self.rules)), 2)


class DuplicateKeys(unittest.TestCase):
    """#434: json.loads keeps the last of two equal keys silently; the validator names each repeat by path."""

    def read(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x.json"
            path.write_text(text, encoding="utf-8")
            return validate.read_json(path)

    def paths(self, text):
        with self.assertRaises(validate.DuplicateKeyError) as caught:
            self.read(text)
        return caught.exception.paths

    def test_clean_file_parses_as_json_loads_does(self):
        text = '{"a": [1, {"b": 2}], "c": {"d": null}, "e": 1.5}'
        self.assertEqual(self.read(text), json.loads(text))

    def test_top_level_repeat_is_named(self):
        self.assertEqual(self.paths('{"a": 1, "b": 2, "a": 3}'), ["a"])

    def test_nested_repeat_gets_a_key_path_with_array_indices(self):
        self.assertEqual(self.paths('{"x": [{}, {"y": {"z": 1, "z": 1}}]}'), ["x/1/y/z"])

    def test_slash_and_tilde_in_a_key_are_escaped_not_read_as_nesting(self):
        # #435 review: "a/b" as one key must not read like key "b" inside key "a".
        self.assertEqual(self.paths('{"a/b": {"x~y": 1, "x~y": 2}, "a": {"b": {}}}'), ["a~1b/x~0y"])

    def test_every_repeat_is_named_outer_object_first(self):
        self.assertEqual(self.paths('{"a": {"k": 1, "k": 2, "k": 3}, "b": [{"m": 0, "m": 0}], "n": 0, "n": 1}'),
                         ["n", "a/k", "a/k", "b/0/m"])

    def test_repeat_inside_an_overwritten_value_waits_for_the_outer_fix(self):
        # The first "a" (with its own repeat) is dropped by the second: only the outer repeat is reachable.
        self.assertEqual(self.paths('{"a": {"k": 1, "k": 2}, "a": 0}'), ["a"])

    def test_equal_keys_in_sibling_objects_are_not_repeats(self):
        self.assertEqual(self.read('[{"k": 1}, {"k": 1}]'), [{"k": 1}, {"k": 1}])

    def test_every_repository_json_file_has_no_repeats(self):
        files = sorted(validate.DATA.rglob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.relative_to(validate.DATA).as_posix()):
                validate.read_json(path)  # raises DuplicateKeyError on a repeat

    def test_main_reports_a_repeat_instead_of_using_the_last_value(self):
        def edit(data):
            path = data / "combat_rules.json"
            path.write_text(path.read_text(encoding="utf-8").replace("{", '{"dup": 1, "dup": 2, ', 1),
                            encoding="utf-8")
        self.assertEqual(run_main_on_copy(edit), (1, [
            "Data validation FAILED:",
            "  - combat_rules.json: duplicate key 'dup' (JSON keeps only the last one)"]))

    def test_main_reports_a_repeat_in_factions_without_crashing(self):
        def edit(data):
            path = data / "factions.json"
            path.write_text(path.read_text(encoding="utf-8").replace("{", '{"setting": 0, "setting": 0, ', 1),
                            encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn("  - factions.json: duplicate key 'setting' (JSON keeps only the last one)", lines)


class BuildingFireChecks(unittest.TestCase):
    """validate.building_fire_errors (#1034, building-fire.md §3, §17 item 1)."""
    W = "combat_rules.json: building_fire"
    # The block the design PR of #714 ships (branch feature/714-building-fire-data). Until the sim issue brings
    # it into data/combat_rules.json, the tests put this copy into the repository doc.
    SHIPPED = {
        "doc": "docs/design/building-fire.md (#714)",
        "classes": {
            "shell": {"ignite_points": 60, "untenable_s": 30, "fall_s": 240, "burn_s": 480,
                      "burnt_state": 2, "spread_m": 4},
            "upper": {"ignite_points": 20, "untenable_s": 10, "fall_s": 120, "burn_s": 600,
                      "burnt_state": 2, "spread_m": 12},
            "whole": {"ignite_points": 16, "untenable_s": 10, "fall_s": 60, "burn_s": 240,
                      "burnt_state": 4, "spread_m": 12},
        },
        "smoke": {"margin_m": 6, "build_s": 30, "fade_s": 60},
    }

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = copy.deepcopy(json.loads((data / "combat_rules.json").read_text(encoding="utf-8")))
        self.doc.setdefault("building_fire", copy.deepcopy(self.SHIPPED))
        self.bf = self.doc["building_fire"]
        # Pin the values the expected messages quote, whatever the repository holds.
        self.doc["garrison"].update(max_capacity=24, door_interval_s=0.5)
        self.doc.setdefault("destruction", {})["max_points"] = 10000

    def errors(self):
        return validate.building_fire_errors(self.doc)

    def test_shipped_block_is_clean(self):
        self.assertEqual(self.errors(), [])

    def test_no_block_no_checks(self):
        del self.doc["building_fire"]
        self.assertEqual(self.errors(), [])

    def test_untenable_before_fall_before_burn(self):                       # 1
        self.bf["classes"]["shell"]["untenable_s"] = 240  # == fall_s
        self.assertIn(f"{self.W}.classes.shell: needs 0 < untenable_s 240 < fall_s 240 < burn_s 480",
                      self.errors())

    def test_fall_before_burn_out(self):                                    # 1
        self.bf["classes"]["whole"]["fall_s"] = 240  # == burn_s
        self.assertEqual(self.errors(),
                         [f"{self.W}.classes.whole: needs 0 < untenable_s 10 < fall_s 240 < burn_s 240"])

    def test_garrison_out_before_the_roof_falls(self):                      # 2
        self.bf["classes"]["upper"]["fall_s"] = 15  # 5 s after untenable, 12 s needed
        self.assertEqual(self.errors(), [
            f"{self.W}.classes.upper: fall_s - untenable_s is 5 s, under the 12 s a full garrison takes to "
            "leave (garrison.max_capacity 24 x door_interval_s 0.5)"])

    def test_exactly_enough_time_to_leave_passes(self):                     # 2, boundary
        self.bf["classes"]["upper"]["fall_s"] = 22  # 12 s after untenable
        self.assertEqual(self.errors(), [])

    def test_smoke_cloud_fits_in_the_burn(self):                            # 3
        self.bf["smoke"].update(build_s=300, fade_s=300)  # 600 > shell 480, whole 240; upper 600 fits
        self.assertEqual(self.errors(), [
            f"{self.W}.classes.shell: burn_s 480 is under smoke.build_s 300 + smoke.fade_s 300",
            f"{self.W}.classes.whole: burn_s 240 is under smoke.build_s 300 + smoke.fade_s 300"])

    def test_burnt_state_is_a_building_damage_state(self):                  # 4
        del self.doc["building_damage"]["states"][4:]  # four states: 0-3
        self.assertEqual(self.errors(), [
            f"{self.W}.classes.whole.burnt_state 4 is not a building_damage state (there are 4)"])

    def test_ignite_points_within_max_points(self):                         # 5
        self.bf["classes"]["shell"]["ignite_points"] = 10001
        self.assertEqual(self.errors(), [
            f"{self.W}.classes.shell.ignite_points 10001 is above destruction.max_points 10000: "
            "F is capped there, so it never catches"])

    def test_ignite_points_unchecked_without_destruction(self):             # 5, destruction is optional
        del self.doc["destruction"]
        self.bf["classes"]["shell"]["ignite_points"] = 10001
        self.assertEqual(self.errors(), [])

    def test_main_runs_the_checks(self):
        def edit(data: Path):
            path = data / "combat_rules.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc.setdefault("building_fire", copy.deepcopy(self.SHIPPED))["smoke"].update(build_s=300, fade_s=300)
            path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
            schema_path = data / "schema" / "combat_rules.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            schema["properties"].setdefault("building_fire", {"type": "object"})  # until the #714 data lands
            schema_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
        validate.load_schema.cache_clear()  # cached by name: else main() reads the repository schema
        self.addCleanup(validate.load_schema.cache_clear)  # and later tests must not see the temporary one
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn(f"  - {self.W}.classes.whole: burn_s 240 is under smoke.build_s 300 + smoke.fade_s 300",
                      lines)


class WeatherChecks(unittest.TestCase):
    """validate.blast_dust_errors and scenario_weather_errors (#937, weather.md §2.3, §3, §5, §11 item 1)."""
    BD = "combat_rules.json: blast_dust"
    S = "maps/greybox_01/scenario_slice.json"

    def setUp(self):
        data = Path(__file__).resolve().parents[2] / "data"
        self.doc = copy.deepcopy(json.loads((data / "combat_rules.json").read_text(encoding="utf-8")))
        self.terrain = validate.load_schema("terrain.schema.json")["properties"]["class"]["enum"]
        self.presets = set(self.doc["weather"]["presets"])
        self.scenario = {"weather": {"start": "fog", "changes": [
            {"at_s": 60, "to": "mist", "over_s": 240}, {"at_s": 300, "to": "haze", "over_s": 300}]}}

    def dust(self):
        return validate.blast_dust_errors(self.doc, self.terrain)

    def wx(self, presets="shipped"):
        return validate.scenario_weather_errors(self.scenario, self.S, self.presets if presets == "shipped"
                                                else presets)

    def test_shipped_blocks_are_clean(self):
        self.assertEqual(self.dust(), [])
        self.assertEqual(self.wx(), [])  # the example schedule: equal end and start is allowed

    def test_no_blocks_no_checks(self):
        del self.doc["blast_dust"]
        self.assertEqual(self.dust(), [])
        self.assertEqual(validate.scenario_weather_errors({}, self.S, set()), [])

    def test_start_and_to_are_presets(self):                                # 1
        self.scenario["weather"]["start"] = "fogg"
        self.scenario["weather"]["changes"][1]["to"] = "sunny"
        self.assertEqual(self.wx(), [
            f"{self.S}: weather.start: 'fogg' is not a combat_rules.json weather.presets key",
            f"{self.S}: weather.changes[1].to: 'sunny' is not a combat_rules.json weather.presets key"])

    def test_weather_needs_the_rules_block(self):                           # 1
        self.assertEqual(self.wx(presets=set()),
                         [f"{self.S}: weather: combat_rules.json has no weather block to name presets from"])

    def test_unusable_rules_checks_only_the_order(self):                    # 1 skipped, 2 still runs
        self.scenario["weather"]["start"] = "fogg"
        self.assertEqual(self.wx(presets=None), [])

    def test_changes_do_not_overlap(self):                                  # 2
        self.scenario["weather"]["changes"] = [{"at_s": 10, "to": "mist", "over_s": 30},
                                               {"at_s": 30, "to": "haze", "over_s": 0}]
        self.assertEqual(self.wx(), [f"{self.S}: weather.changes[1]: starts at 30 s, before changes[0] ends "
                                     "(10 + 30 s)"])

    def test_changes_do_not_overlap_in_ticks(self):                         # 2, #1087
        # 0.025 + 0.025 <= 0.05 in seconds, but each rounds to 1 tick: 1 + 1 > 1 (the sim refuses it).
        self.scenario["weather"]["changes"] = [{"at_s": 0.025, "to": "mist", "over_s": 0.025},
                                               {"at_s": 0.05, "to": "haze", "over_s": 0}]
        self.assertEqual(self.wx(), [f"{self.S}: weather.changes[1]: starts at tick 1, before changes[0] ends "
                                     "at tick 2 (times round to 0.05 s ticks)"])

    def test_tick_rule_reports_once(self):                                  # 2, #1087
        # A seconds overlap is reported in seconds only, not again in ticks.
        self.scenario["weather"]["changes"] = [{"at_s": 10, "to": "mist", "over_s": 30},
                                               {"at_s": 30, "to": "haze", "over_s": 0}]
        self.assertEqual(len(self.wx()), 1)

    def test_whole_tick_times_pass(self):                                   # 2, #1087
        # Binary-exact times: the seconds rule compares doubles in both the sim and here, so 0.05 + 0.1 > 0.15.
        self.scenario["weather"]["changes"] = [{"at_s": 0.25, "to": "mist", "over_s": 0.5},
                                               {"at_s": 0.75, "to": "haze", "over_s": 0}]
        self.assertEqual(self.wx(), [])

    def test_weather_ticks_rounds_like_llround(self):                       # #1087
        # A half-tick time is (2k+1)/40 s, never binary-exact, so pin the IEEE double products the cases rely on
        # (round-to-nearest multiply, the same on every platform) before the rounding itself.
        self.assertEqual([s * 20 for s in (0.025, 0.075, 0.125, 299.975)], [0.5, 1.5, 2.5, 5999.5])
        self.assertEqual([validate.weather_ticks(s) for s in (0, 0.025, 0.075, 0.125, 0.024, 60, 299.975)],
                         [0, 1, 2, 3, 0, 1200, 6000])
        # round() would give 0 and 2 for the halves 0.5 and 2.5 ticks; llround gives 1 and 3.
        self.assertNotEqual(round(0.025 * 20), validate.weather_ticks(0.025))

    def test_dust_weapon_is_indirect_he(self):                              # 3
        self.doc["blast_dust"]["weapons"]["agl_40"] = {"radius_m": 4, "build_s": 1, "life_s": 8, "fade_s": 4}
        self.doc["blast_dust"]["weapons"]["rifle_556"] = {"radius_m": 4, "build_s": 1, "life_s": 8, "fade_s": 4}
        self.assertEqual(self.dust(), [
            f"{self.BD}.weapons.agl_40: he.weapons delivery is 'direct', needs 'indirect' "
            "(direct HE raises no dust cloud, weather.md §5)",
            f"{self.BD}.weapons.rifle_556: not a he.weapons key"])

    def test_direct_soft_is_not_indirect(self):                             # 3
        self.doc["blast_dust"]["weapons"]["cannon_120"] = {"radius_m": 4, "build_s": 1, "life_s": 8, "fade_s": 4}
        self.assertEqual(len(self.dust()), 1)

    def test_radius_even_and_cloud_fits_its_life(self):                     # 4
        self.doc["blast_dust"]["weapons"]["mortar_81"].update(radius_m=7, build_s=1, fade_s=12, life_s=12)
        self.assertEqual(self.dust(), [
            f"{self.BD}.weapons.mortar_81: radius_m 7 must be even (whole 2 m cells)",
            f"{self.BD}.weapons.mortar_81: build_s 1 + fade_s 12 is over life_s 12"])

    def test_no_dust_terrain_is_a_terrain_class(self):                      # 5
        self.doc["blast_dust"]["no_dust_terrain"].append("swamp")
        self.assertEqual(self.dust(), [f"{self.BD}.no_dust_terrain: 'swamp' is not a terrain.csv class"])

    def test_main_checks_scenario_weather(self):
        def edit(data: Path):
            path = data / "maps" / "greybox_01" / "scenario_slice.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["weather"] = {"start": "fogg"}
            path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        code, lines = run_main_on_copy(edit)
        self.assertEqual(code, 1)
        self.assertIn(f"  - {self.S}: weather.start: 'fogg' is not a combat_rules.json weather.presets key", lines)


class RepositoryData(unittest.TestCase):
    def test_repository_data_validates(self):
        self.assertEqual(validate.main(), 0)


if __name__ == "__main__":
    unittest.main()
