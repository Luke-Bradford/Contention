"""Tests for ruin_fire_table.py (#1073).

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import unittest

import ruin_fire_table as rft

SHA = "b" * 64


def doc():
    return {"pieces": {
        "r14_render_wall_2m_1f_crest_a": {"tile": 7, "openings": []},
        "r14_brick_breach_2m_a": {"tile": 1, "openings": [
            {"xz_m": [1.0125, 1.5375], "span_m": [0.525, 0.675], "lintel_m": 1.875},
            {"xz_m": [0.5, 0.75], "span_m": [0.25, 0.5], "lintel_m": 1.0}]},
    }}


class Rows(unittest.TestCase):
    def test_sorted_with_openings(self):
        got = rft.rows(doc())
        self.assertEqual([r[0] for r in got], ["r14_brick_breach_2m_a", "r14_render_wall_2m_1f_crest_a"])
        self.assertEqual(got[0][1], 1)
        self.assertEqual(got[0][2][0], (1.0125, 1.5375, 0.525, 0.675))
        self.assertEqual(got[1][2], [])

    def test_rejects_bad_records(self):
        for pid, rec in (("r14_brick_roof_sagged", {"tile": 1, "openings": []}),          # not a wall or breach
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 0, "openings": []}),   # tile 0 is reserved
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 256, "openings": []}),
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": True, "openings": []}),
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 3, "openings": None}),
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 3, "openings": [{"xz_m": [1.0], "span_m": [1, 1]}]}),
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 3, "openings": [{"xz_m": [1, float("nan")], "span_m": [1, 1]}]}),
                         ("r14_brick_wall_2m_1f_crest_a", {"tile": 3, "openings": [{"xz_m": [1, 1], "span_m": [0, 1]}]})):
            with self.subTest(pid=pid, rec=rec), self.assertRaises(ValueError):
                rft.rows({"pieces": {pid: rec}})
        with self.assertRaises(ValueError):
            rft.rows({"pieces": {}})


class Render(unittest.TestCase):
    def test_table(self):
        text = rft.render(doc(), SHA)
        self.assertTrue(text.startswith(rft.HEADER))
        self.assertIn(f'GRuinFireIndexSha256 = TEXT("{SHA}")', text)
        # first opening and count per piece, the openings in piece order
        self.assertIn('{TEXT("r14_brick_breach_2m_a"), 1, 0, 2},', text)
        self.assertIn('{TEXT("r14_render_wall_2m_1f_crest_a"), 7, 2, 0},', text)
        self.assertIn("{1.0125f, 1.5375f, 0.5250f, 0.6750f},", text)
        self.assertIn("GRuinFireOpeningCount = 2;", text)

    def test_no_openings_still_compiles(self):
        text = rft.render({"pieces": {"r14_stone_wall_1m_1f_stump_a": {"tile": 2, "openings": []}}}, SHA)
        self.assertIn("GRuinFireOpenings[] = {{0.f, 0.f, 0.f, 0.f}}; // none", text)
        self.assertIn("GRuinFireOpeningCount = 0;", text)


class Committed(unittest.TestCase):
    def test_table_is_the_release(self):
        """The committed table names the pinned release (CI has no pack: the hash ties the two)."""
        with open(rft.RELEASE, encoding="utf-8") as f:
            release = json.load(f)
        with open(rft.OUT, encoding="utf-8") as f:
            head = f.read().splitlines()[:2]
        self.assertEqual(head, [rft.HEADER, rft.SHA_LINE.format(release["index_sha256"])])

    @unittest.skipUnless(os.path.isfile(os.path.join(rft.DEFAULT, "ruin_fire.json")), "no Fire1035 pack on this machine")
    def test_table_is_current(self):
        d, sha = rft.load(rft.DEFAULT)
        with open(rft.OUT, encoding="utf-8") as f:
            self.assertEqual(f.read(), rft.render(d, sha))


if __name__ == "__main__":
    unittest.main()
