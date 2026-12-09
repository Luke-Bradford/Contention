"""Tests for street_wear.py: the distances the street's ground wear is drawn from, and the checks on its layout.

  python -m unittest discover -s tools/unreal -v
"""
import math
import unittest

import street_wear
from street_wear import WearError

ROAD = (-7.0, -60.0, 7.0, 180.0)
SIDE = (4.5, 116.5, 80.0, 123.5)


class HardDistanceTest(unittest.TestCase):
    def test_distance_is_measured_from_the_nearest_edge(self):
        self.assertAlmostEqual(street_wear.hard_distance(10.0, 0.0, [ROAD]), 3.0)
        self.assertAlmostEqual(street_wear.hard_distance(-12.0, 50.0, [ROAD]), 5.0)

    def test_distance_is_negative_inside_a_surface(self):
        self.assertAlmostEqual(street_wear.hard_distance(0.0, 0.0, [ROAD]), -7.0)
        self.assertAlmostEqual(street_wear.hard_distance(6.0, 0.0, [ROAD]), -1.0)

    def test_distance_past_a_corner_is_to_the_corner(self):
        self.assertAlmostEqual(street_wear.hard_distance(10.0, 184.0, [ROAD]), 5.0)

    def test_the_nearest_of_several_surfaces_wins(self):
        # 2 m north of the side street, 33 m east of the road.
        self.assertAlmostEqual(street_wear.hard_distance(40.0, 125.5, [ROAD, SIDE]), 2.0)
        self.assertAlmostEqual(street_wear.hard_distance(40.0, 125.5, [ROAD]), 33.0)


class PathDistanceTest(unittest.TestCase):
    SEGS = [(0.0, 0.0, 10.0, 0.0, 0.5)]

    def test_distance_is_to_the_paths_edge_not_its_centre_line(self):
        self.assertAlmostEqual(street_wear.path_distance(5.0, 2.0, self.SEGS), 1.5)

    def test_distance_is_negative_on_the_path(self):
        self.assertAlmostEqual(street_wear.path_distance(5.0, 0.0, self.SEGS), -0.5)

    def test_distance_past_an_end_is_to_the_end_point(self):
        self.assertAlmostEqual(street_wear.path_distance(13.0, 4.0, self.SEGS), 4.5)
        self.assertAlmostEqual(street_wear.path_distance(-3.0, -4.0, self.SEGS), 4.5)

    def test_no_paths_is_far_from_any_path(self):
        self.assertEqual(street_wear.path_distance(0.0, 0.0, []), street_wear.FAR_M)

    def test_a_slanted_segment(self):
        segs = street_wear.segments([(1.0, [(0.0, 0.0), (10.0, 10.0)])])
        self.assertAlmostEqual(street_wear.path_distance(10.0, 0.0, segs), math.sqrt(50.0) - 1.0)


class SegmentsTest(unittest.TestCase):
    def test_a_polyline_gives_one_segment_per_pair_of_points_with_its_half_width(self):
        segs = street_wear.segments([(0.8, [(0, 0), (4, 0), (4, 3)]), (0.5, [(1, 1), (2, 2)])])
        self.assertEqual(segs, [(0.0, 0.0, 4.0, 0.0, 0.8), (4.0, 0.0, 4.0, 3.0, 0.8), (1.0, 1.0, 2.0, 2.0, 0.5)])

    def test_no_paths_at_all_is_allowed(self):
        self.assertEqual(street_wear.segments([]), [])

    def test_a_path_of_one_point_is_refused(self):
        with self.assertRaisesRegex(WearError, "at least two points"):
            street_wear.segments([(0.5, [(0, 0)])])

    def test_a_repeated_point_is_refused(self):
        # It would be a segment of no length: a division by zero in the material.
        with self.assertRaisesRegex(WearError, "two points in a row"):
            street_wear.segments([(0.5, [(0, 0), (1, 1), (1, 1)])])

    def test_a_half_width_of_zero_or_less_or_too_wide_is_refused(self):
        for half in (0.0, -1.0, street_wear.MAX_HALF_WIDTH_M + 0.1):
            with self.assertRaisesRegex(WearError, "half width"):
                street_wear.segments([(half, [(0, 0), (1, 1)])])

    def test_a_coordinate_that_is_not_a_finite_number_is_refused(self):
        for bad in (float("nan"), float("inf"), "3", None, True):
            with self.assertRaisesRegex(WearError, "not a finite number"):
                street_wear.segments([(0.5, [(0, 0), (bad, 1)])])

    def test_a_coordinate_off_the_level_is_refused(self):
        with self.assertRaisesRegex(WearError, "beyond"):
            street_wear.segments([(0.5, [(0, 0), (street_wear.MAX_COORD_M + 1, 1)])])

    def test_a_malformed_path_or_point_is_refused(self):
        with self.assertRaisesRegex(WearError, "expected .half width, points."):
            street_wear.segments([(0.5, [(0, 0), (1, 1)], "extra")])
        with self.assertRaisesRegex(WearError, "is not .x, y."):
            street_wear.segments([(0.5, [(0, 0), (1, 1, 1)])])

    def test_more_segments_than_the_material_takes_is_refused(self):
        points = [(i, i % 2) for i in range(street_wear.MAX_SEGMENTS + 2)]
        with self.assertRaisesRegex(WearError, "at most"):
            street_wear.segments([(0.5, points)])
        self.assertEqual(len(street_wear.segments([(0.5, points[:-1])])), street_wear.MAX_SEGMENTS)


class RectsTest(unittest.TestCase):
    def test_good_rects_come_back_as_floats(self):
        self.assertEqual(street_wear.check_rects([(-7, -60, 7, 180)]), [ROAD])

    def test_no_rects_or_too_many_is_refused(self):
        for rects in ([], [ROAD] * (street_wear.MAX_RECTS + 1)):
            with self.assertRaisesRegex(WearError, "hard surfaces: expected"):
                street_wear.check_rects(rects)

    def test_a_rect_without_area_is_refused(self):
        for rect in ((7, 0, -7, 10), (0, 5, 10, 5)):
            with self.assertRaisesRegex(WearError, "no area"):
                street_wear.check_rects([rect])

    def test_a_rect_of_the_wrong_shape_or_with_a_bad_number_is_refused(self):
        with self.assertRaisesRegex(WearError, "expected .x0, y0, x1, y1."):
            street_wear.check_rects([(0, 0, 1)])
        with self.assertRaisesRegex(WearError, "not a finite number"):
            street_wear.check_rects([(0, 0, float("nan"), 1)])


class Vec2:
    """A float2, with the handful of operations the generated material code uses."""

    def __init__(self, x, y):
        self.x, self.y = float(x), float(y)

    def _other(self, o):
        return o if isinstance(o, Vec2) else Vec2(o, o)

    def __add__(self, o):
        o = self._other(o)
        return Vec2(self.x + o.x, self.y + o.y)

    def __sub__(self, o):
        o = self._other(o)
        return Vec2(self.x - o.x, self.y - o.y)

    def __mul__(self, o):
        o = self._other(o)
        return Vec2(self.x * o.x, self.y * o.y)


def _each(function):
    """A scalar function of two arguments, applied per component when either is a Vec2 (as HLSL does)."""
    def apply(a, b):
        if isinstance(a, Vec2) or isinstance(b, Vec2):
            a, b = Vec2._other(None, a), Vec2._other(None, b)
            return Vec2(function(a.x, b.x), function(a.y, b.y))
        return function(a, b)
    return apply


def run_hlsl(code, wx, wy, warp=(0.0, 0.0)):
    """Run the text street_wear.hlsl() made, as the material would: (hard, path). The code is turned into Python
    line by line (types dropped, braces dropped, `return` kept as the result); anything it uses that is not listed
    here fails the test. eval/exec are safe here: the only text they see is what street_wear.hlsl() generated in
    this test from numbers, and they run with no builtins."""
    names = {
        "__builtins__": {}, "float2": Vec2, "WX": wx, "WY": wy, "Warp": Vec2(*warp),
        "abs": lambda v: Vec2(abs(v.x), abs(v.y)) if isinstance(v, Vec2) else abs(v),
        "max": _each(max), "min": _each(min),
        "length": lambda v: math.hypot(v.x, v.y),
        "dot": lambda a, b: a.x * b.x + a.y * b.y,
        "saturate": lambda v: max(0.0, min(1.0, v)),
    }
    for line in code.split("\n"):
        for statement in line.strip().strip("{}").split(";"):
            statement = statement.strip()
            if not statement:
                continue
            if statement.startswith("return "):
                result = eval(statement[len("return "):], names)   # noqa: S307 (the text is this repo's own)
                return result.x, result.y
            for kind in ("float2 ", "float "):
                if statement.startswith(kind):
                    statement = statement[len(kind):]
            exec(statement, names)   # noqa: S102
    raise AssertionError("the code does not return")


class HlslParityTest(unittest.TestCase):
    """The material's distances are the Python ones: the generated code is run, not read."""
    RECTS = [ROAD, SIDE]
    SEGS = street_wear.segments([(0.7, [(-7.0, 37.0), (-20.0, 44.0), (-37.0, 52.0)]),
                                 (1.0, [(28.0, 160.3), (64.0, 160.3)])])
    POINTS = [(0.0, 0.0), (10.0, 0.0), (-12.0, 50.0), (10.0, 184.0), (40.0, 125.5), (40.0, 120.0), (-20.0, 44.0),
              (-25.0, 49.0), (-7.0, 37.0), (-80.0, -90.0), (46.0, 161.0), (70.0, 158.0), (333.3, -271.7)]

    def test_generated_code_gives_the_python_distances(self):
        code = street_wear.hlsl(self.RECTS, self.SEGS, 3.0)
        for x, y in self.POINTS:
            hard, path = run_hlsl(code, *street_wear.world_cm(x, y))
            self.assertAlmostEqual(hard, street_wear.hard_distance(x, y, self.RECTS), places=2, msg=f"hard at {x}, {y}")
            self.assertAlmostEqual(path, street_wear.path_distance(x, y, self.SEGS), places=2, msg=f"path at {x}, {y}")

    def test_generated_code_with_no_paths_is_far_from_any(self):
        _hard, path = run_hlsl(street_wear.hlsl(self.RECTS, [], 3.0), *street_wear.world_cm(10.0, 20.0))
        self.assertEqual(path, street_wear.FAR_M)

    def test_the_warp_looks_the_path_up_that_many_metres_off_and_leaves_the_hard_surfaces(self):
        code = street_wear.hlsl(self.RECTS, self.SEGS, 3.0)
        x, y = -25.0, 49.0
        hard, path = run_hlsl(code, *street_wear.world_cm(x, y), warp=(0.5, -0.25))
        self.assertAlmostEqual(hard, street_wear.hard_distance(x, y, self.RECTS), places=2)
        self.assertAlmostEqual(path, street_wear.path_distance(x + 1.5, y - 0.75, self.SEGS), places=2)

    def test_north_in_the_layout_is_negative_world_y(self):
        # The convention tree placement and the material share (world_cm). The road runs from y = -60 to 180: a
        # point 4 m north of its north end is 4 m from it, and with the sign of y lost it would be 124 m south
        # of its south end.
        self.assertEqual(street_wear.world_cm(3.0, 184.0), (300.0, -18400.0))
        code = street_wear.hlsl([ROAD], [], 0.0)
        hard, _path = run_hlsl(code, *street_wear.world_cm(0.0, 184.0))
        self.assertAlmostEqual(hard, 4.0, places=2)
        wrong, _path = run_hlsl(code, 0.0, 18400.0)
        self.assertAlmostEqual(wrong, 124.0, places=2)


class HlslTest(unittest.TestCase):
    def test_one_block_per_rect_and_per_segment(self):
        segs = street_wear.segments([(0.8, [(0, 0), (4, 0), (4, 3)])])
        code = street_wear.hlsl([ROAD, SIDE], segs, 2.0)
        self.assertEqual(code.count("hard = min("), 2)
        self.assertEqual(code.count("path = min("), 2)
        self.assertTrue(code.endswith("return float2(hard, path);"))

    def test_world_y_is_flipped_to_the_streets_north(self):
        self.assertIn("float2(WX, -WY) * 0.01", street_wear.hlsl([ROAD], [], 0.0))

    def test_a_rect_is_written_as_centre_and_half_size(self):
        code = street_wear.hlsl([ROAD], [], 0.0)
        self.assertIn("float2(0.000, 60.000)", code)
        self.assertIn("float2(7.000, 120.000)", code)

    def test_a_segment_carries_its_start_direction_length_squared_and_half_width(self):
        code = street_wear.hlsl([ROAD], [(1.0, 2.0, 4.0, 6.0, 0.75)], 0.0)
        self.assertIn("float2(1.000, 2.000)", code)
        self.assertIn("float2(3.000, 4.000)", code)
        self.assertIn("/ 25.0000)", code)
        self.assertIn("- 0.750)", code)

    def test_the_warp_moves_only_the_path_lookup(self):
        code = street_wear.hlsl([ROAD], [(0.0, 0.0, 1.0, 0.0, 0.5)], 2.5)
        self.assertIn("float2 w = p + Warp * 2.500;", code)
        self.assertIn("abs(p - ", code)       # the hard surfaces read the unwarped position
        self.assertIn("float2 a = w - ", code)

    def test_a_warp_that_is_not_finite_is_refused(self):
        with self.assertRaisesRegex(WearError, "not a finite number"):
            street_wear.hlsl([ROAD], [], float("nan"))


if __name__ == "__main__":
    unittest.main()
