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


class RoadsRespectBuildingsTests(unittest.TestCase):
    """Buildings are authoritative: nothing is paved over a footprint (PO, 2026-12-06)."""

    # a 20 m x 20 m block centred on the bbox centre (51.955, 20.14)
    DLAT, DLON = 10 / 111_320, 10 / (111_320 * 0.6157)
    BLOCK = [(51.955 - DLAT, 20.14 - DLON), (51.955 - DLAT, 20.14 + DLON),
             (51.955 + DLAT, 20.14 + DLON), (51.955 + DLAT, 20.14 - DLON)]
    ACROSS = [(51.955, 20.14 - 4 * DLON), (51.955, 20.14 + 4 * DLON)]  # 80 m west-east through it

    def run_with(self, *extra):
        return x.convert({"elements": [way(1, {"building": "apartments"}, self.BLOCK, closed=True), *extra]}, BBOX)["features"]

    def test_road_through_a_block_becomes_a_passage_run(self):
        out = self.run_with(way(2, {"highway": "service", "service": "alley"}, self.ACROSS))
        runs = [f for f in out if f["layer"] == "road_service"]
        self.assertEqual([bool(f.get("under")) for f in sorted(runs, key=lambda f: f["pts"][0][0])], [False, True, False])
        under = next(f for f in runs if f.get("under"))
        xs = [p[0] for p in under["pts"]]
        self.assertAlmostEqual(min(xs), -10, delta=2.1)   # cut where it meets the wall (2 m steps)
        self.assertAlmostEqual(max(xs), 10, delta=2.1)

    def test_mapped_passage_and_indoor_and_tunnel(self):
        passage = way(2, {"highway": "footway", "tunnel": "building_passage"}, self.ACROSS)
        indoor = way(3, {"highway": "footway", "indoor": "yes"}, self.ACROSS)
        tunnel = way(4, {"highway": "primary", "tunnel": "yes"}, self.ACROSS)
        out = self.run_with(passage, indoor, tunnel)
        paths = [f for f in out if f["layer"] == "path"]
        self.assertEqual(len(paths), 1)
        self.assertTrue(paths[0]["under"])
        self.assertFalse([f for f in out if f["layer"] == "road_main"])

    def test_width_from_tags(self):
        self.assertEqual(x.width_of("road_local", {"width": "7.5"}), 7.5)
        self.assertEqual(x.width_of("road_local", {"width": "5,5 m"}), 5.5)
        self.assertEqual(x.width_of("road_main", {"lanes": "4"}), 13.0)
        self.assertEqual(x.width_of("path", {"lanes": "2"}), 1.8)
        self.assertEqual(x.width_of("road_service", {"width": "huge"}), 3.5)

    def test_trees_never_stand_in_buildings_or_on_carriageways(self):
        def tree(i, lat, lon):
            return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": {"natural": "tree"}}
        road = way(2, {"highway": "residential"}, [(51.952, 20.13), (51.952, 20.15)])
        out = self.run_with(road, tree(10, 51.955, 20.14),            # inside the block
                            tree(11, 51.952, 20.137),                  # on the road centreline
                            tree(12, 51.952 + 20 / 111_320, 20.137))   # 20 m off the road
        trees = [f for f in out if f["layer"] == "tree"]
        self.assertEqual(len(trees), 1)
        self.assertGreater(trees[0]["pts"][0][1], -350)


if __name__ == "__main__":
    unittest.main()
