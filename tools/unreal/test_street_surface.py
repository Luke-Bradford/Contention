"""Tests for street_surface.py: the second read of a tiling scan, and where water lies on the road.

  python -m unittest discover -s tools/unreal -v
"""
import math
import unittest

import street_surface
from street_surface import SurfaceError

HALF = 4.5
ROAD = {"puddle": (0.84, 0.92), "gutter": 0.26, "ragged": 0.06, "damp_margin": 0.14, "puddle_dull": 0.5,
        "ruts": {"at": (1.5, 3.1), "half": 0.3, "add": 0.04}}
SECOND = {"tile": 5.9, "turn": 33.0, "offset": (0.37, 0.61), "edge": (0.42, 0.58), "weights": (0.65, 0.35)}


class Float2:
    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)


def run_hlsl(code, **inputs):
    """Run a Custom node body street_surface made, as the material would, and return its result (a float, or
    (x, y) for a float2). The text is turned into Python statement by statement (the `float` in front of a
    declaration dropped, `return` kept as the result); anything it uses that is not listed here fails the test.
    eval/exec are safe here: the only text they see is what street_surface generated in this test from numbers,
    and they run with no builtins."""
    names = {"__builtins__": {}, "float2": Float2, "abs": abs, "max": max, "min": min,
             "smoothstep": street_surface.smoothstep, "saturate": lambda v: max(0.0, min(1.0, v))}
    names.update(inputs)
    for statement in code.replace("\n", " ").split(";"):
        statement = statement.strip()
        if not statement:
            continue
        if statement.startswith("return "):
            result = eval(statement[len("return "):], names)   # noqa: S307 (the text is this repo's own)
            return (result.x, result.y) if isinstance(result, Float2) else result
        if statement.startswith("float "):
            statement = statement[len("float "):]
        exec(statement, names)   # noqa: S102
    raise AssertionError("the code does not return")


class SecondReadCheckTest(unittest.TestCase):
    def test_a_good_second_read_comes_back_as_floats(self):
        out = street_surface.check_second(3.5, dict(SECOND, tile=6))
        self.assertEqual(out, dict(SECOND, tile=6.0))
        self.assertIsInstance(out["tile"], float)

    def test_a_tile_close_to_the_firsts_is_refused(self):
        # 3.5 m and 3.9 m would beat into a pattern 34 m long.
        for tile in (3.5, 3.9, 3.0):
            with self.assertRaisesRegex(SurfaceError, "within a fifth"):
                street_surface.check_second(3.5, dict(SECOND, tile=tile))
        street_surface.check_second(3.5, dict(SECOND, tile=4.3))
        street_surface.check_second(3.5, dict(SECOND, tile=2.8))

    def test_a_turn_near_a_multiple_of_90_degrees_is_refused(self):
        for turn in (0.0, 90.0, -90.0, 180.0, 85.0, -8.0):
            with self.assertRaisesRegex(SurfaceError, "multiple of 90"):
                street_surface.check_second(3.5, dict(SECOND, turn=turn))
        for turn in (33.0, -41.0, 45.0, 100.5, -170.0 + 25.0):
            street_surface.check_second(3.5, dict(SECOND, turn=turn))

    def test_an_edge_that_does_not_rise_is_refused(self):
        for edge in ((0.5, 0.5), (0.6, 0.4), (0.4,), (0.4, 1.2)):
            with self.assertRaises(SurfaceError):
                street_surface.check_second(3.5, dict(SECOND, edge=edge))

    def test_weights_that_do_not_add_up_to_one_are_refused(self):
        with self.assertRaisesRegex(SurfaceError, "add up to 1"):
            street_surface.check_second(3.5, dict(SECOND, weights=(0.6, 0.3)))
        with self.assertRaisesRegex(SurfaceError, "expected"):
            street_surface.check_second(3.5, dict(SECOND, weights=(1.0,)))

    def test_a_value_that_is_not_a_finite_number_or_is_out_of_range_is_refused(self):
        for key, bad in (("tile", float("nan")), ("tile", 0.0), ("tile", 501.0), ("turn", "33"), ("turn", 200.0),
                         ("turn", True), ("offset", (0.2, float("inf"))), ("offset", (0.2,)), ("offset", (1.5, 0.0))):
            with self.assertRaises(SurfaceError, msg=f"{key}={bad!r}"):
                street_surface.check_second(3.5, dict(SECOND, **{key: bad}))


class TurnTest(unittest.TestCase):
    def test_a_quarter_turn_takes_x_to_y(self):
        x, y = street_surface.turned(1.0, 0.0, 90.0)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 1.0)

    def test_a_turn_keeps_lengths(self):
        x, y = street_surface.turned(3.0, -4.0, 33.0)
        self.assertAlmostEqual(math.hypot(x, y), 5.0)

    def test_generated_code_turns_as_the_python_does(self):
        for turn in (33.0, -41.0, 27.0, 120.0):
            for point in ((1.0, 0.0), (0.3, -2.5), (-17.25, 40.5)):
                got = run_hlsl(street_surface.turn_hlsl(turn), P=Float2(*point))
                want = street_surface.turned(*point, turn)
                self.assertAlmostEqual(got[0], want[0], places=4)
                self.assertAlmostEqual(got[1], want[1], places=4)


class SecondShareTest(unittest.TestCase):
    SECOND = street_surface.check_second(3.5, SECOND)

    def test_low_fields_show_the_first_read_and_high_fields_the_second(self):
        self.assertEqual(street_surface.second_share(0.1, 0.2, self.SECOND), 0.0)
        self.assertEqual(street_surface.second_share(0.9, 0.8, self.SECOND), 1.0)

    def test_the_middle_of_the_edge_is_half_of_each(self):
        self.assertAlmostEqual(street_surface.second_share(0.5, 0.5, self.SECOND), 0.5)

    def test_the_slow_field_counts_for_more_than_the_quick_one(self):
        self.assertGreater(street_surface.second_share(0.6, 0.4, self.SECOND),
                           street_surface.second_share(0.4, 0.6, self.SECOND))

    def test_generated_code_gives_the_python_share(self):
        code = street_surface.second_share_hlsl(self.SECOND)
        for slow in (0.0, 0.3, 0.45, 0.5, 0.55, 0.7, 1.0):
            for quick in (0.0, 0.4, 0.5, 0.6, 1.0):
                self.assertAlmostEqual(run_hlsl(code, Slow=slow, Quick=quick),
                                       street_surface.second_share(slow, quick, self.SECOND), places=3)


class GutterBandTest(unittest.TestCase):
    def test_the_band_is_inside_the_kerb_only(self):
        self.assertEqual(street_surface.gutter_band(0.0, HALF), 0.0)       # the centre line
        self.assertEqual(street_surface.gutter_band(HALF - 1.6, HALF), 0.0)
        self.assertEqual(street_surface.gutter_band(HALF - 0.2, HALF), 1.0)
        self.assertEqual(street_surface.gutter_band(HALF + 0.2, HALF), 0.0)   # on the kerb stones


class RoadWaterTest(unittest.TestCase):
    def test_a_field_that_leaves_the_open_road_dry_fills_the_gutter(self):
        pool_open, damp_open = street_surface.road_water(0.5, 0.7, 0.7, 0.5, ROAD, HALF)
        pool_gutter, _damp = street_surface.road_water(HALF - 0.2, 0.7, 0.7, 0.5, ROAD, HALF)
        self.assertEqual((pool_open, damp_open), (0.0, 0.0))
        self.assertEqual(pool_gutter, 1.0)

    def test_the_damp_margin_starts_before_the_pool_and_is_full_where_the_pool_is(self):
        pool, damp = street_surface.road_water(0.5, 0.78, 0.78, 0.5, ROAD, HALF)   # below the pool's threshold
        self.assertEqual(pool, 0.0)
        self.assertGreater(damp, 0.0)
        for level in (0.6, 0.75, 0.86, 0.9, 0.99):
            pool, damp = street_surface.road_water(0.5, level, level, 0.5, ROAD, HALF)
            self.assertGreaterEqual(damp, pool)
        self.assertEqual(street_surface.road_water(0.5, 0.99, 0.99, 0.5, ROAD, HALF), (1.0, 1.0))

    def test_a_rut_adds_its_share_at_its_centre_and_nothing_a_half_width_off(self):
        at = ROAD["ruts"]["at"][0]
        level = ROAD["puddle"][0] - ROAD["damp_margin"]   # the damp margin's own threshold: any more shows
        self.assertGreater(street_surface.road_water(at, level, level, 0.5, ROAD, HALF)[1], 0.0)
        self.assertEqual(street_surface.road_water(at + ROAD["ruts"]["half"], level, level, 0.5, ROAD, HALF)[1], 0.0)

    def test_the_quick_field_moves_the_edge_by_ragged(self):
        level = ROAD["puddle"][0]
        self.assertEqual(street_surface.road_water(0.5, level, level, 0.5, ROAD, HALF)[0], 0.0)
        self.assertGreater(street_surface.road_water(0.5, level, level, 1.0, ROAD, HALF)[0], 0.0)

    def test_generated_code_gives_the_python_water_on_both_sides_of_the_street(self):
        code = street_surface.road_water_hlsl(ROAD, HALF)
        for ax in (0.0, 1.5, 1.7, 3.1, 3.3, 3.9, 4.3, 4.47, 4.6, 12.0):
            for field, field2, detail in ((0.2, 0.3, 0.5), (0.7, 0.7, 0.5), (0.8, 0.76, 0.1), (0.9, 0.86, 0.9),
                                          (1.0, 1.0, 1.0), (0.62, 0.71, 0.33)):
                want = street_surface.road_water(ax, field, field2, detail, ROAD, HALF)
                for side in (1.0, -1.0):
                    got = run_hlsl(code, WX=side * ax * 100.0, Field=field, Field2=field2, Detail=detail)
                    self.assertAlmostEqual(got[0], want[0], places=3, msg=f"pool at {ax}")
                    self.assertAlmostEqual(got[1], want[1], places=3, msg=f"damp at {ax}")


class RoadWaterCheckTest(unittest.TestCase):
    def test_good_constants_pass(self):
        self.assertEqual(street_surface.check_road_water(ROAD, HALF), (ROAD, HALF))

    def test_a_road_too_narrow_for_two_gutters_is_refused(self):
        with self.assertRaisesRegex(SurfaceError, "half width"):
            street_surface.check_road_water(ROAD, 2.0)

    def test_a_damp_margin_that_reaches_below_zero_is_refused(self):
        with self.assertRaisesRegex(SurfaceError, "damp_margin"):
            street_surface.check_road_water(dict(ROAD, puddle=(0.1, 0.2), damp_margin=0.14), HALF)

    def test_a_puddle_ramp_that_does_not_rise_is_refused(self):
        with self.assertRaisesRegex(SurfaceError, "does not rise"):
            street_surface.check_road_water(dict(ROAD, puddle=(0.9, 0.9)), HALF)

    def test_a_rut_off_the_road_or_of_no_width_is_refused(self):
        with self.assertRaisesRegex(SurfaceError, "ruts at"):
            street_surface.check_road_water(dict(ROAD, ruts=dict(ROAD["ruts"], at=(1.5, 6.0))), HALF)
        with self.assertRaisesRegex(SurfaceError, "ruts half"):
            street_surface.check_road_water(dict(ROAD, ruts=dict(ROAD["ruts"], half=0.0)), HALF)

    def test_a_puddle_dull_of_zero_is_refused(self):
        # The road material divides a pool's share by it.
        with self.assertRaisesRegex(SurfaceError, "puddle_dull"):
            street_surface.check_road_water(dict(ROAD, puddle_dull=0.0), HALF)

    def test_a_value_that_is_not_a_finite_number_is_refused(self):
        for key in ("gutter", "ragged", "damp_margin", "puddle_dull"):
            for bad in (float("nan"), "0.1", None, True):
                with self.assertRaisesRegex(SurfaceError, "not a finite number", msg=f"{key}={bad!r}"):
                    street_surface.check_road_water(dict(ROAD, **{key: bad}), HALF)


if __name__ == "__main__":
    unittest.main()
