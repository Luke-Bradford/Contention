"""Tests for street_roadside_plan.py (plain Python): python tools/unreal/test_street_roadside_plan.py"""
import ast
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_roadside_plan as plan  # noqa: E402

SLOTS = [(3.3, -35.0, 90.0, "saloon", "parked"), (-3.3, -22.0, 270.0, "hatch", "parked"),
         (3.3, 4.0, 90.0, "hatch", "abandoned"), (1.8, 47.0, 215.0, "saloon", "burnt"),
         (-52.0, 66.0, 20.0, "hatch", "husk"), (40.0, 155.0, 100.0, "hatch", "burnt")]
LINE = ("pole_timber_upright", "pole_concrete_upright", "pole_timber_leaning", "pole_concrete_upright",
        "pole_concrete_leaning", "pole_concrete_snapped")


class CapsuleTests(unittest.TestCase):
    def test_segment_distance(self):
        self.assertAlmostEqual(plan.segment_distance((0, 0, 4, 0), (0, 3, 4, 3)), 3.0)
        self.assertEqual(plan.segment_distance((0, 0, 4, 4), (0, 4, 4, 0)), 0.0)       # they cross
        self.assertAlmostEqual(plan.segment_distance((0, 0, 1, 0), (4, 4, 4, 9)), 5.0)  # end to end

    def test_overlaps_includes_radii_and_margin(self):
        a, b = plan.circle(0, 0, 1.0), plan.circle(3.0, 0, 1.0)
        self.assertFalse(plan.overlaps(a, b))
        self.assertTrue(plan.overlaps(a, b, margin=1.5))
        self.assertTrue(plan.overlaps(a, plan.circle(1.9, 0, 1.0)))

    def test_capsule_against_a_box(self):
        wall = plan.box(0.0, 0.0, 10.0, 1.0)
        self.assertTrue(plan.overlaps(plan.circle(5.0, 1.5, 0.6), wall))
        self.assertFalse(plan.overlaps(plan.circle(5.0, 2.5, 0.6), wall))
        # A car lying along the wall, close to it, clears it only by its width.
        car = plan.car_capsule(5.0, 1.8, 0.0, "saloon", "parked")
        self.assertTrue(plan.overlaps(car, wall))
        self.assertFalse(plan.overlaps(plan.car_capsule(5.0, 2.2, 0.0, "saloon", "parked"), wall))

    def test_car_capsule_follows_the_yaw(self):
        c = plan.car_capsule(10.0, 20.0, 90.0, "saloon", "parked")
        self.assertAlmostEqual(c[1], 10.0, places=6)
        self.assertAlmostEqual(c[3], 10.0, places=6)
        self.assertLess(c[2], 20.0)
        self.assertGreater(c[4], 20.0)
        self.assertAlmostEqual(c[5], plan.FOOTPRINT[("saloon", "parked")][1] / 2.0)

    def test_two_boxes_are_refused(self):
        with self.assertRaises(plan.PlanError):
            plan.overlaps(plan.box(0, 0, 1, 1), plan.box(2, 2, 3, 3))

    def test_conflicts_names_what_is_hit(self):
        shape = plan.circle(0, 0, 1.0)
        found = plan.conflicts(shape, [("tree", plan.circle(1.5, 0, 0.5)), ("far", plan.circle(20, 0, 0.5))], 0.2)
        self.assertEqual(found, ["tree"])


class CarTests(unittest.TestCase):
    def test_deterministic_and_seeded(self):
        self.assertEqual(plan.cars(SLOTS), plan.cars(SLOTS))
        self.assertNotEqual([c["id"] for c in plan.cars(SLOTS)], [c["id"] for c in plan.cars(SLOTS, seed=1)])

    def test_variants_belong_to_the_slot(self):
        for slot, car in zip(SLOTS, plan.cars(SLOTS)):
            self.assertIn(car["id"], plan.VARIANTS[(slot[3], slot[4])])
            self.assertEqual((car["x"], car["y"], car["yaw_deg"]), slot[:3])

    def test_no_two_neighbours_share_a_variant(self):
        # A dozen parked saloons close together must all differ, or the plan says it cannot.
        slots = [(3.3, y, 90.0, "saloon", "parked") for y in (0.0, 5.0, 10.0)]
        ids = [c["id"] for c in plan.cars(slots, seed=7)]
        self.assertEqual(len(set(ids)), 3)
        with self.assertRaises(plan.PlanError):
            plan.cars(slots + [(3.3, 15.0, 90.0, "saloon", "parked")])

    def test_far_cars_may_repeat(self):
        slots = [(3.3, 0.0, 90.0, "saloon", "burnt"), (3.3, 100.0, 90.0, "saloon", "burnt")]
        self.assertEqual([c["id"] for c in plan.cars(slots)], ["saloon_burnt", "saloon_burnt"])

    def test_two_burnt_saloons_side_by_side_are_refused(self):
        with self.assertRaises(plan.PlanError):
            plan.cars([(0.0, 0.0, 0.0, "saloon", "burnt"), (0.0, 10.0, 0.0, "saloon", "burnt")])

    def test_bad_slots(self):
        for bad in ([(0, 0, 0, "saloon")], [(0, 0, 0, "truck", "parked")], [(0, 0, float("nan"), "saloon", "parked")],
                    [(0, 0, 0, "saloon", "new")]):
            with self.assertRaises(plan.PlanError):
                plan.cars(bad)

    def test_check_cars_finds_overlaps_and_repeats(self):
        a = {"x": 0.0, "y": 0.0, "yaw_deg": 0.0, "body": "saloon", "state": "parked", "id": "saloon_parked"}
        b = dict(a, x=1.0)
        self.assertEqual(len(plan.check_cars([a, b])), 2)   # the same variant, and on each other
        self.assertEqual(plan.check_cars([a, dict(a, x=30.0)]), [])

    def test_every_variant_id_is_in_the_kit(self):
        # Round nine's two bodies: three parked and three abandoned paints, one each of the other five states (11 ids a body);
        # the seven bodies of run 12-civ: two parked, one each of the other six (8 ids a body).
        self.assertEqual(len(plan.CAR_IDS), 2 * 11 + 7 * 8)
        self.assertEqual(set(plan.FOOTPRINT), set(plan.VARIANTS))
        self.assertEqual(len(plan.VARIANTS), len(plan.BODIES) * len(plan.STATES))

    def test_the_c_plus_plus_body_table_has_the_parked_lengths_of_the_footprints(self):
        # ContentionCivilFleet.cpp picks a body to fit a map car's footprint from its own table of lengths: it must say what
        # FOOTPRINT says (the parked body's length), or the two drift apart silently.
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Source", "Contention", "Private",
                            "ContentionCivilFleet.cpp")
        with open(path, encoding="utf-8") as f:
            table = dict(re.findall(r'\{TEXT\("([a-z_]+)"\),\s*([0-9.]+)f\}', f.read()))
        self.assertEqual(set(table), set(plan.BODIES))
        for body in plan.BODIES:
            self.assertAlmostEqual(float(table[body]), plan.FOOTPRINT[(body, "parked")][0], places=3, msg=body)

    def test_ids_are_body_then_state_then_paint(self):
        self.assertIn("city_bus_parked_ochre", plan.CAR_IDS)
        self.assertEqual(plan.VARIANTS[("pickup", "crushed")], ("pickup_crushed",))
        self.assertEqual(plan.VARIANTS[("saloon", "abandoned")],
                         ("saloon_abandoned", "saloon_abandoned_oxblood", "saloon_abandoned_ivory"))
        self.assertEqual(len(set(plan.CAR_IDS)), len(plan.CAR_IDS))   # #602: no id twice

    def test_a_footprint_is_longer_than_it_is_wide_except_a_flipped_car(self):
        for (body, state), (length, width) in plan.FOOTPRINT.items():
            if state != "flipped":
                self.assertGreater(length, width, (body, state))
            self.assertGreater(width, 1.5, (body, state))


class ScorchTests(unittest.TestCase):
    def test_a_stain_lies_under_each_burnt_or_husk_car_at_its_place_and_yaw(self):
        slots = [(1.0, 2.0, 10.0, "saloon", "parked"), (3.0, 4.0, 20.0, "hatch", "burnt"), (50.0, 4.0, 30.0, "saloon", "husk"),
                 (80.0, 4.0, 40.0, "hatch", "abandoned"), (110.0, 4.0, 50.0, "saloon", "burnt")]
        self.assertEqual(plan.scorch_slots(plan.cars(slots)), [(3.0, 4.0, 20.0), (50.0, 4.0, 30.0), (110.0, 4.0, 50.0)])

    def test_the_street_has_five_stains_for_its_three_burnt_and_two_husk_cars(self):
        # setup_street_map.ROADSIDE_CARS (read from the source, which cannot be imported without Unreal)
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup_street_map.py")
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        slots = next(ast.literal_eval(n.value) for n in tree.body
                     if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "ROADSIDE_CARS" for t in n.targets))
        self.assertEqual(len(plan.scorch_slots(plan.cars(slots))), 5)
        self.assertEqual([s[4] for s in slots].count("burnt"), 3)
        self.assertEqual([s[4] for s in slots].count("husk"), 2)


class PoleTests(unittest.TestCase):
    def setUp(self):
        self.line = plan.pole_line(6.3, -14.0, 35.0, LINE)

    def test_poles_run_north_at_the_spacing(self):
        ys = [p["y"] for p in self.line["poles"]]
        self.assertEqual(ys, [-14.0, 21.0, 56.0, 91.0, 126.0, 161.0])
        self.assertTrue(all(p["x"] == 6.3 and p["yaw_deg"] == 90.0 for p in self.line["poles"]))

    def test_one_span_between_each_two(self):
        self.assertEqual(len(self.line["spans"]), len(LINE) - 1)

    def test_upright_pair_at_35_m_uses_the_kits_span_at_the_midpoint(self):
        first = self.line["spans"][0]
        self.assertEqual((first["id"], first["x"], first["y"], first["generated"]), ("cable_span_35m", 6.3, 3.5, False))

    def test_other_spans_are_generated_for_their_pair(self):
        self.assertEqual([s["id"] for s in self.line["spans"][1:]], ["cable_gen_12", "cable_gen_23", "cable_gen_34", "cable_gen_45"])
        self.assertTrue(all(s["generated"] for s in self.line["spans"][1:]))

    def test_generated_pivot_is_the_plan_centre_of_the_ends(self):
        # make_span.py's placement.json for the same ends: x 38.5, y 1.68855 for the span from pole 1 (upright) to pole 2
        # (leaning timber): in sim metres that is (6.3 - 1.68855, 38.5).
        span = self.line["spans"][1]
        self.assertAlmostEqual(span["x"], 6.3 - 1.68855, places=4)
        self.assertAlmostEqual(span["y"], 38.5, places=4)
        last = self.line["spans"][4]
        self.assertAlmostEqual(last["y"], 143.5, places=4)

    def test_config_runs_between_matching_terminals(self):
        cfg = plan.span_config(self.line["poles"], 2)   # leaning timber to upright concrete
        self.assertEqual(cfg["starts"][0], [56.0, 2.6446033, 8.6545019])
        self.assertEqual(cfg["ends"][2], [91.0, 0.79, 9.015])
        self.assertEqual(cfg["mode"], "intact")
        self.assertEqual(cfg["sag_m"], 1.5)

    def test_the_span_to_the_snapped_pole_is_severed_and_ends_on_the_stump(self):
        cfg = plan.span_config(self.line["poles"], 4)
        self.assertEqual(cfg["mode"], "severed")
        self.assertEqual(cfg["ends"], [[161.0, y, 2.9] for y in (-0.4, 0.0, 0.4)])

    def test_sag_grows_with_the_square_of_the_span(self):
        poles = plan.pole_line(0.0, 0.0, 70.0, ("pole_concrete_upright", "pole_timber_upright"))["poles"]
        self.assertAlmostEqual(plan.span_config(poles, 0)["sag_m"], 6.0)

    def test_no_two_neighbours_are_the_same_variant(self):
        ids = [p["id"] for p in self.line["poles"]]
        self.assertTrue(all(a != b for a, b in zip(ids, ids[1:])))
        with self.assertRaises(plan.PlanError):
            plan.pole_line(0.0, 0.0, 35.0, ("pole_timber_upright", "pole_timber_upright"))

    def test_a_snapped_pole_must_be_last(self):
        with self.assertRaises(plan.PlanError):
            plan.pole_line(0.0, 0.0, 35.0, ("pole_timber_upright", "pole_concrete_snapped", "pole_timber_upright"))

    def test_bad_lines(self):
        for args in ((0.0, 0.0, 0.0, LINE), (0.0, 0.0, 35.0, ("pole_timber_upright",)),
                     (0.0, 0.0, 35.0, ("pole_timber_upright", "pole_wooden")), (float("nan"), 0.0, 35.0, LINE)):
            with self.assertRaises(plan.PlanError):
                plan.pole_line(*args)

    def test_shapes_include_the_fallen_part_towards_the_road(self):
        shapes = dict(plan.pole_shapes(self.line["poles"]))
        fallen = [shape for name, shape in shapes.items() if name.startswith("fallen")]
        self.assertEqual(len(fallen), 1)
        # At yaw 90 the pole's +Y is west: the far end of the fallen part is 6 m west of the pole and 3.7 m north.
        self.assertAlmostEqual(fallen[0][3], 6.3 - 6.0, places=6)
        self.assertAlmostEqual(fallen[0][4], 161.0 + 3.7, places=6)
        self.assertEqual(len(shapes), len(LINE) + 1)

    def test_dumped_configs_are_the_generators_input(self):
        poles = self.line["poles"]
        with tempfile.TemporaryDirectory() as folder:
            plan.dump_span_configs(poles, os.path.join(folder, "cable_gen_"))
            for i in range(len(poles) - 1):
                with open(os.path.join(folder, f"cable_gen_{i}{i + 1}.json"), encoding="utf-8") as f:
                    self.assertEqual(json.load(f), json.loads(json.dumps(plan.span_config(poles, i))))

    def test_every_pole_id_is_known(self):
        for pid in plan.POLE_IDS:
            plan._terminals(pid)


def street_constants():
    """ROADSIDE_CARS and ROADSIDE_POLES as setup_street_map.py writes them (read from its source: it cannot be imported
    without the editor), so these tests judge the street's own layout and not a copy of it."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup_street_map.py")
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("ROADSIDE_CARS", "ROADSIDE_POLES"):
            found[node.targets[0].id] = ast.literal_eval(node.value)
    return found


class StreetLayoutTests(unittest.TestCase):
    def setUp(self):
        consts = street_constants()
        self.slots = consts["ROADSIDE_CARS"]
        self.poles = consts["ROADSIDE_POLES"]

    def test_the_streets_cars_plan_and_pass_their_own_checks(self):
        planned = plan.cars(self.slots)
        self.assertEqual(plan.check_cars(planned), [])

    def test_the_fleet_is_on_the_street_new_to_wrecked(self):
        counts = {}
        for _x, _y, _yaw, _body, state in self.slots:
            counts[state] = counts.get(state, 0) + 1
        self.assertEqual(counts, {"parked": 6, "abandoned": 2, "shot_up": 1, "burnt": 3, "husk": 2, "crushed": 1, "flipped": 1})
        self.assertEqual(set(counts), set(plan.STATES))   # every state of the fleet
        self.assertEqual({body for _x, _y, _yaw, body, _s in self.slots}, set(plan.BODIES))   # and every body

    def test_paints_are_spread(self):
        # The parked and abandoned cars are all different: none is used twice.
        ids = [c["id"] for c in plan.cars(self.slots) if c["state"] in ("parked", "abandoned")]
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_burnt_car_in_the_road_is_a_saloon_near_the_view_axis(self):
        road = [c for c in plan.cars(self.slots) if c["state"] == "burnt" and abs(c["x"]) < 4.5]
        self.assertEqual([(c["id"]) for c in road], ["saloon_burnt"])

    def test_the_pole_line_is_about_35_m_with_one_snapped_and_some_leaning(self):
        line = plan.pole_line(self.poles["x"], self.poles["y0"], self.poles["spacing"], self.poles["poles"])
        self.assertEqual(self.poles["spacing"], 35.0)
        ids = [p["id"] for p in line["poles"]]
        self.assertEqual(sum(i.endswith("_snapped") for i in ids), 1)
        self.assertGreaterEqual(sum(i.endswith("_leaning") for i in ids), 2)
        self.assertEqual(sum(s["generated"] for s in line["spans"]) + 1, len(line["spans"]))

    def test_leaning_poles_lean_towards_the_road(self):
        # The line is on the road's east side and runs north (yaw 90): the pole's local +Y is west, and every leaning pole's
        # insulators are on its +Y side.
        self.assertGreater(self.poles["x"], 4.5)
        for pid in self.poles["poles"]:
            if pid.endswith("_leaning"):
                self.assertTrue(all(ty > 0 for _tx, ty, _tz in plan.TERMINALS[pid]), pid)


if __name__ == "__main__":
    unittest.main()
