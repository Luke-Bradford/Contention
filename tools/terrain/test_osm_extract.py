"""Offline tests for osm_extract (no network). Run: python -m unittest discover tools/terrain"""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import osm_extract as x  # noqa: E402

BBOX = (51.95, 20.13, 51.96, 20.15)


def way(id_, tags, coords, closed=False):
    nodes = list(range(len(coords)))
    if closed:
        coords = coords + [coords[0]]
        nodes = nodes + [0]
    return {"type": "way", "id": id_, "tags": tags, "nodes": nodes,
            "geometry": [{"lat": a, "lon": b} for a, b in coords]}


SQUARE = [(51.955, 20.14), (51.955, 20.1401), (51.9551, 20.1401), (51.9551, 20.14)]


class ClassifyTests(unittest.TestCase):
    def test_layers(self):
        self.assertEqual(x.classify({"building": "house"}), ("building", "house"))
        self.assertEqual(x.classify({"building": "yes", "shop": "bakery"}), ("building", "retail"))
        self.assertEqual(x.classify({"highway": "service", "service": "alley"}), ("road_service", "alley"))
        self.assertEqual(x.classify({"barrier": "hedge"}), ("barrier", "hedge"))
        self.assertEqual(x.classify({"landuse": "forest"}), ("wood", "mixed"))
        self.assertEqual(x.classify({"highway": "street_lamp"}), ("lamp", "street_lamp"))
        self.assertIsNone(x.classify({"amenity": "bench"}))

    def test_allowlisted_kinds_pass_and_others_become_other(self):
        self.assertEqual(x.safe_kind(*x.classify({"landuse": "forest", "leaf_type": "needleleaved"})), "needleleaved")
        self.assertEqual(x.safe_kind(*x.classify({"landuse": "forest", "leaf_type": "kowalski"})), "other")
        self.assertEqual(x.safe_kind(*x.classify({"natural": "water", "water": "pond"})), "pond")
        self.assertEqual(x.safe_kind(*x.classify({"natural": "water", "water": "Jezioro Kowalskie"})), "other")
        self.assertEqual(x.safe_kind(*x.classify({"natural": "tree", "leaf_type": "broadleaved"})), "broadleaved")
        # fixed-tuple layers have no list and pass through unchanged
        self.assertEqual(x.safe_kind(*x.classify({"barrier": "hedge"})), "hedge")

    def test_building_wins_over_landuse(self):
        self.assertEqual(x.classify({"building": "church", "landuse": "religious"})[0], "building")


class ConvertTests(unittest.TestCase):
    def test_names_and_addresses_never_reach_output(self):
        resp = {"elements": [
            way(1, {"building": "apartments", "building:levels": "4", "name": "Blok Kowalskiego",
                    "addr:street": "Ulica Prawdziwa", "addr:housenumber": "7"}, SQUARE, closed=True),
            way(2, {"building": "St Mary's Church"}, SQUARE, closed=True),
            way(4, {"building": "kowalski"}, SQUARE, closed=True),
            way(5, {"highway": "service", "service": "stmarys"}, [(51.953, 20.133), (51.954, 20.134)]),
            way(3, {"highway": "residential", "name": "Ulica Prawdziwa", "ref": "DW707"},
                [(51.951, 20.131), (51.952, 20.132)]),
        ]}
        text = json.dumps(x.convert(resp, BBOX), ensure_ascii=False)
        for leak in ("Kowalski", "kowalski", "Prawdziwa", "DW707", "Mary", "stmarys"):
            self.assertNotIn(leak, text)
        out = x.convert(resp, BBOX)["features"]
        kinds = sorted(f["kind"] for f in out)
        self.assertEqual(kinds, ["apartments", "other", "other", "other", "residential"])
        apt = next(f for f in out if f["kind"] == "apartments")
        self.assertEqual(apt["levels"], 4)
        self.assertTrue(apt["closed"])

    def test_projection_is_metres_from_centre(self):
        resp = {"elements": [{"type": "node", "id": 9, "lat": 51.955, "lon": 20.14,
                              "tags": {"highway": "street_lamp"}}]}
        out = x.convert(resp, BBOX)
        self.assertEqual(out["features"][0]["pts"], [[0.0, 0.0]])
        w, h = out["size_m"]
        self.assertAlmostEqual(h, 1113.2, delta=1)
        self.assertAlmostEqual(w, 1371, delta=5)  # 0.02 deg lon at 51.955 N
        self.assertIn("OpenStreetMap", out["attribution"])

    def test_output_order_is_stable(self):
        a = way(1, {"barrier": "fence"}, [(51.951, 20.131), (51.952, 20.132)])
        b = way(2, {"building": "house"}, SQUARE, closed=True)
        self.assertEqual(x.convert({"elements": [a, b]}, BBOX), x.convert({"elements": [b, a]}, BBOX))
        # same first point and kind, different shape: still a fixed order
        c = way(3, {"barrier": "fence"}, [(51.951, 20.131), (51.953, 20.139)])
        self.assertEqual(x.convert({"elements": [a, c]}, BBOX), x.convert({"elements": [c, a]}, BBOX))

    def test_levels_parsing(self):
        self.assertEqual(x.levels_of({"building:levels": "2,5"}), 2)
        self.assertIsNone(x.levels_of({"building:levels": "many"}))
        self.assertIsNone(x.levels_of({}))


if __name__ == "__main__":
    unittest.main()
