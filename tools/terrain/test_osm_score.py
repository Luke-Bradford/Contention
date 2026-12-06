"""Offline tests for osm_score (no network). Run: python -m unittest discover tools/terrain"""
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import osm_score as m  # noqa: E402


class BBoxTests(unittest.TestCase):
    def test_bbox_around_is_square_in_km(self):
        s, w, n, e = m.bbox_around(52.0, 21.0, 2.0)
        self.assertAlmostEqual((n - s) * 111.32, 2.0, places=2)
        self.assertAlmostEqual((e - w) * 111.32 * math.cos(math.radians(52.0)), 2.0, places=2)

    def test_bad_inputs_are_refused(self):
        with self.assertRaises(ValueError):
            m.bbox_around(52.0, 21.0, 50)
        for bad in ("1,2,3", "52,21,51,22", "52,21,53,22", "x,1,2,3"):
            with self.assertRaises(ValueError):
                m.parse_bbox(bad)

    def test_town_names_cannot_inject_query_text(self):
        self.assertIn('"Garwolin"', m.town_query("Garwolin", "pl"))
        self.assertIn('"Łuków"', m.town_query("Łuków", "PL"))
        for bad in ('x"];out;', "a;b", "", "a\nb"):
            with self.assertRaises(ValueError):
                m.town_query(bad, "PL")
        with self.assertRaises(ValueError):
            m.town_query("Garwolin", "POL")


class QueryAndScoreTests(unittest.TestCase):
    def test_one_count_per_category_in_order(self):
        q = m.count_query((51.9, 21.6, 51.92, 21.63))
        self.assertEqual(q.count("out count;"), len(m.CATEGORIES))
        self.assertIn("[bbox:51.900000,21.600000,51.920000,21.630000]", q)
        self.assertIn('(way["landuse"="forest"];way["natural"="wood"];);out count;', q)

    def response(self, values):
        return {"elements": [{"type": "count", "tags": {"total": str(v)}} for v in values]}

    def test_parse_counts_maps_by_position(self):
        counts = m.parse_counts(self.response(range(len(m.CATEGORIES))))
        self.assertEqual(counts["buildings"], 0)
        self.assertEqual(counts["trees"], len(m.CATEGORIES) - 1)
        with self.assertRaises(ValueError):
            m.parse_counts(self.response([1, 2]))

    def test_detail_and_mix_raise_the_score(self):
        base = {k: 0 for k, _s, _w in m.CATEGORIES}
        town = dict(base, buildings=2000, typed_buildings=1800, apartments=60, shops=80,
                    woods=10, farmland=40, paths=300, street_lamps=500, fences=400)
        bare = dict(town, typed_buildings=0, street_lamps=0, fences=0)
        only_town = dict(town, woods=0, farmland=0)
        s_town, missing = m.score(town, 4.0)
        self.assertEqual(missing, [])
        self.assertGreater(s_town, m.score(bare, 4.0)[0])
        s_only, missing_only = m.score(only_town, 4.0)
        self.assertEqual(missing_only, ["woods", "farmland"])
        self.assertGreater(s_town, s_only)


class PickPlaceTests(unittest.TestCase):
    def node(self, id_, place, pop=None):
        tags = {"place": place, "name": "Łuków"}
        if pop is not None:
            tags["population"] = str(pop)
        return {"type": "node", "id": id_, "lat": 51.9, "lon": 22.3, "tags": tags}

    def test_town_beats_same_named_village(self):
        picked = m.pick_place([self.node(1, "village", 300), self.node(2, "town", 29000)])
        self.assertEqual(picked["id"], 2)

    def test_population_then_id_break_ties(self):
        self.assertEqual(m.pick_place([self.node(5, "village", 10), self.node(6, "village", 900)])["id"], 6)
        self.assertEqual(m.pick_place([self.node(8, "village"), self.node(7, "village")])["id"], 7)
        self.assertIsNone(m.pick_place([]))


class ResponseTests(unittest.TestCase):
    def test_html_error_page_is_refused(self):
        page = b"<html><body><p>Error: runtime error: open64: 2 No such file</p></body></html>"
        with self.assertRaisesRegex(RuntimeError, "runtime error: open64"):
            m.decode_response("text/html; charset=utf-8", page)
        self.assertEqual(m.decode_response("application/json", b'{"elements": []}'), {"elements": []})

    def test_busy_html_page_is_retryable(self):
        page = b"<p>Error: runtime error: open64: 0 Success /osm3s_osm_base Dispatcher_Client::request_read_and_idx::timeout. The server is probably too busy</p>"
        with self.assertRaises(m.OverpassBusy):
            m.decode_response("text/html", page)

    def test_query_timeout_is_not_retried(self):
        page = b"<p>Error: runtime error: Query timed out in \"query\" at line 3 after 91 seconds.</p>"
        with self.assertRaises(RuntimeError) as ctx:
            m.decode_response("text/html", page)
        self.assertNotIsInstance(ctx.exception, m.OverpassBusy)

    def test_post_retries_a_dropped_connection(self):
        import io
        import urllib.error
        from unittest import mock

        class Resp(io.BytesIO):
            headers = {"Content-Type": "application/json"}

        calls = []

        def fake_urlopen(req, timeout):
            calls.append(1)
            if len(calls) == 1:
                raise urllib.error.URLError(ConnectionResetError(10054, "reset"))
            return Resp(b'{"elements": []}')

        with mock.patch.object(m.urllib.request, "urlopen", fake_urlopen), mock.patch.object(m.time, "sleep") as slept:
            self.assertEqual(m.post("x"), {"elements": []})
        self.assertEqual(len(calls), 2)
        slept.assert_called_once_with(10.0)

    def test_retry_delay_honours_retry_after(self):
        self.assertEqual(m.retry_delay(0, "7"), 7.0)
        self.assertEqual(m.retry_delay(0, "99999"), 300.0)
        self.assertEqual(m.retry_delay(2, None), 40.0)
        self.assertEqual(m.retry_delay(1, "Wed, 21 Oct 2026 07:28:00 GMT"), 20.0)

    def test_error_text_cannot_close_the_comment(self):
        safe = m.comment_safe("bad --> <script>x</script>\nnext")
        self.assertNotIn("--", safe)
        self.assertNotIn(">", safe)
        self.assertNotIn("\n", safe)


if __name__ == "__main__":
    unittest.main()
