import unittest

import street_specks as specks

EXTENT = (0.0, 0.0, 30.0, 30.0)


def covered(w, h, rgba, channel):
    return sum(1 for v in rgba[channel::4] if v > 0.0) / (w * h)


class FlecksTest(unittest.TestCase):
    def test_the_same_inputs_give_the_same_flecks(self):
        a = specks.flecks(EXTENT, lambda x, y: 0.3, lambda x, y: 0.3)
        b = specks.flecks(EXTENT, lambda x, y: 0.3, lambda x, y: 0.3)
        self.assertEqual(a, b)
        self.assertGreater(len(a), 50)

    def test_no_chance_no_flecks_and_a_sure_chance_one_to_a_cell(self):
        self.assertEqual(specks.flecks(EXTENT, lambda x, y: 0.0, lambda x, y: 0.0), [])
        sure = specks.flecks(EXTENT, lambda x, y: 1.0, lambda x, y: 0.0)
        self.assertTrue(all(f[0] == 0 for f in sure))
        cells = int(30.0 / specks.CELL_M) ** 2
        self.assertLessEqual(len(sure), cells)
        self.assertGreater(len(sure), cells * 0.6)   # the margin takes the edge cells'

    def test_a_denser_place_holds_more_flecks(self):
        sparse = specks.flecks(EXTENT, lambda x, y: 0.1, lambda x, y: 0.0)
        east = specks.flecks(EXTENT, lambda x, y: 0.8 if x > 15.0 else 0.0, lambda x, y: 0.0)
        self.assertTrue(all(f[1] > 15.0 - specks.CELL_M for f in east))
        self.assertGreater(len(east), len(sparse))

    def test_changing_one_kinds_density_moves_no_fleck_of_the_other(self):
        a = [f for f in specks.flecks(EXTENT, lambda x, y: 0.2, lambda x, y: 0.2) if f[0] == 1]
        b = [f for f in specks.flecks(EXTENT, lambda x, y: 0.7, lambda x, y: 0.2) if f[0] == 1]
        self.assertEqual(a, b)

    def test_none_stands_in_the_margin_and_sizes_are_in_range(self):
        for kind, x, y, a, b, angle in specks.flecks(EXTENT, lambda x, y: 1.0, lambda x, y: 1.0):
            self.assertTrue(specks.MARGIN_M <= x <= 30.0 - specks.MARGIN_M and specks.MARGIN_M <= y <= 30.0 - specks.MARGIN_M)
            self.assertTrue(specks.RADIUS_M[0] <= a <= specks.RADIUS_M[1])
            self.assertTrue(b <= a)


class FieldTest(unittest.TestCase):
    def test_the_texture_has_the_extents_size_and_an_opaque_alpha(self):
        w, h, rgba = specks.field((0.0, 0.0, 10.0, 20.0), 4, lambda x, y: 0.5, lambda x, y: 0.5)
        self.assertEqual((w, h, len(rgba)), (40, 80, 40 * 80 * 4))
        self.assertEqual(set(rgba[3::4]), {1.0})
        self.assertEqual(set(rgba[2::4]), {0.0})
        self.assertTrue(all(0.0 <= v <= 1.0 for v in rgba))

    def test_each_kind_lands_in_its_own_channel(self):
        w, h, soil = specks.field(EXTENT, 4, lambda x, y: 0.5, lambda x, y: 0.0)
        self.assertGreater(covered(w, h, soil, 0), 0.02)
        self.assertEqual(covered(w, h, soil, 1), 0.0)
        w, h, tufts = specks.field(EXTENT, 4, lambda x, y: 0.0, lambda x, y: 0.5)
        self.assertEqual(covered(w, h, tufts, 0), 0.0)
        self.assertGreater(covered(w, h, tufts, 1), 0.02)

    def test_north_is_the_top_row(self):
        w, h, rgba = specks.field((0.0, 0.0, 30.0, 30.0), 4, lambda x, y: 1.0 if y > 20.0 else 0.0, lambda x, y: 0.0)
        top = sum(rgba[0::4][r * w + c] for r in range(h // 3) for c in range(w))
        bottom = sum(rgba[0::4][r * w + c] for r in range(2 * h // 3, h) for c in range(w))
        self.assertGreater(top, 0.0)
        self.assertEqual(bottom, 0.0)

    def test_the_edge_of_the_texture_is_clear(self):
        w, h, rgba = specks.field(EXTENT, 4, lambda x, y: 1.0, lambda x, y: 1.0)
        edge = [(r, c) for r in range(h) for c in range(w) if r in (0, h - 1) or c in (0, w - 1)]
        self.assertTrue(all(rgba[(r * w + c) * 4] == 0.0 and rgba[(r * w + c) * 4 + 1] == 0.0 for r, c in edge))


class ChancesTest(unittest.TestCase):
    DAMAGE = [(0.0, 0.0, 10.0, 1.0)]

    def test_soil_thickens_at_the_damage_and_on_a_path_and_tufts_thin_out(self):
        far = lambda x, y: 50.0   # no path anywhere near
        soil, tuft = specks.chances(self.DAMAGE, far)
        self.assertGreater(soil(0.0, 0.0), soil(30.0, 0.0))
        self.assertEqual(soil(30.0, 0.0), specks.SOIL_BASE)
        self.assertLess(tuft(0.0, 0.0), tuft(30.0, 0.0))
        self.assertEqual(tuft(30.0, 0.0), specks.TUFT_BASE)
        self.assertEqual(tuft(0.0, 0.0), 0.0)
        on_path, _t = specks.chances(self.DAMAGE, lambda x, y: -1.0)
        self.assertAlmostEqual(on_path(30.0, 0.0), specks.SOIL_BASE + specks.SOIL_PATH)

    def test_the_chances_stay_probabilities_where_the_two_add_up(self):
        soil, tuft = specks.chances(self.DAMAGE * 3, lambda x, y: -1.0)
        self.assertGreaterEqual(soil(0.0, 0.0), 0.0)
        self.assertTrue(0.0 <= tuft(0.0, 0.0) <= 1.0)


class CheckTest(unittest.TestCase):
    def test_bad_extents_are_refused(self):
        for bad in ((0, 0, 0, 10), (5, 0, 1, 10), (0, 0, 10), (0, 0, float("nan"), 10), (0, 0, 1e5, 1e5)):
            with self.assertRaises(specks.SpecksError):
                specks.check_extent(bad, 4)
        with self.assertRaises(specks.SpecksError):
            specks.check_extent(EXTENT, 0.5)


if __name__ == "__main__":
    unittest.main()
