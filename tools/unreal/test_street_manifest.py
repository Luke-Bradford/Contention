"""Tests for street_manifest.py, on the grey-box folder that make_street_test_assets.py writes.

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import shutil
import struct
import tempfile
import unittest

import make_street_test_assets
import street_manifest


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.manifest = make_street_test_assets.write_assets(self.root)

    def rewrite(self, change):
        """Apply change(manifest dict) and write it back."""
        change(self.manifest)
        with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(self.manifest, f)

    def rejects(self, change, text):
        self.rewrite(change)
        with self.assertRaises(street_manifest.ManifestError) as caught:
            street_manifest.load(self.root)
        self.assertIn(text, str(caught.exception))

    def test_reads_the_test_folder(self):
        assets, warnings = street_manifest.load(self.root)
        self.assertEqual(warnings, [])
        self.assertEqual([a["id"] for a in assets], ["panel_block_a", "panel_block_b", "corner_house"])
        a, b, house = assets
        self.assertTrue(os.path.isabs(a["mesh"]) and os.path.isfile(a["mesh"]))
        self.assertEqual(len(a["lods"]), 1)
        self.assertEqual(sorted(a["textures"]), ["base_color", "masks", "normal", "orm"])
        self.assertNotIn("masks", b["textures"])  # optional
        self.assertEqual(b["lods"], [])
        self.assertEqual(house["place"], [{"x": 21.0, "y": 24.0, "yaw_deg": 90.0}])
        self.assertEqual(house["collision"], "mesh")
        self.assertEqual(a["size_m"], [46.0, 14.0, 27.0])

    def test_unknown_keys_are_ignored(self):
        def change(m):
            m["note"] = "x"
            m["assets"][0].update({"long_side": "x", "entrances_face": "-Y", "forward": "+X"})
        self.rewrite(change)
        assets, _ = street_manifest.load(self.root)
        self.assertEqual(len(assets), 3)

    def test_layers_manifest_is_optional_and_must_stay_inside_the_folder(self):
        assets, _ = street_manifest.load(self.root)
        self.assertIsNone(assets[0]["layers_manifest"])
        with open(os.path.join(self.root, "panel_block_a", "layers.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.rewrite(lambda m: m["assets"][0].update(layers_manifest="panel_block_a/layers.json"))
        assets, _ = street_manifest.load(self.root)
        self.assertTrue(os.path.isabs(assets[0]["layers_manifest"]))
        self.assertTrue(assets[0]["layers_manifest"].endswith("layers.json"))
        self.rejects(lambda m: m["assets"][0].update(layers_manifest="../../elsewhere.json"), "leaves the asset folder")
        self.rejects(lambda m: m["assets"][0].update(layers_manifest="panel_block_a/base_color.png"),
                     "is not one of .json")
        self.rejects(lambda m: m["assets"][0].update(layers_manifest="panel_block_a/none.json"), "is missing")

    def test_rejects_unknown_version(self):
        self.rejects(lambda m: m.update(version=2), "version 2 is not supported")
        self.rejects(lambda m: m.update(version="1"), "version '1' is not supported")
        self.rejects(lambda m: m.update(version=True), "is not supported")
        self.rejects(lambda m: m.pop("version"), "version None is not supported")

    def test_rejects_paths_that_leave_the_folder(self):
        outside = os.path.join(os.path.dirname(self.root), "outside_" + os.path.basename(self.root) + ".fbx")
        with open(outside, "wb") as f:
            f.write(b"x")
        self.addCleanup(os.remove, outside)
        up = "../" + os.path.basename(outside)
        self.rejects(lambda m: m["assets"][0].update(mesh=up), "leaves the asset folder")
        self.rejects(lambda m: m["assets"][0].update(mesh="panel_block_a/../../" + os.path.basename(outside)),
                     "leaves the asset folder")
        self.rejects(lambda m: m["assets"][0].update(mesh=outside), "is not a relative path")
        self.rejects(lambda m: m["assets"][0].update(mesh="/" + os.path.basename(outside)), "is not a relative path")
        self.rejects(lambda m: m["assets"][0].update(mesh="C:panel_block_a/panel_block_a.glb"),
                     "is not a relative path")
        self.rejects(lambda m: m["assets"][0].update(mesh="panel_block_a/panel_block_a.glb", lods=[up]),
                     "leaves the asset folder")

    def test_rejects_a_backslash_in_a_path_on_every_os(self):
        # Windows reads "\" as a separator and Linux as part of a file name: neither gets to decide (#512).
        cases = (
            # A file that is there, and a step out of the folder, if "\" separates:
            (lambda a: a["textures"].update(orm="panel_block_a\\orm.png"), "use forward slashes"),
            (lambda a: a["textures"].update(orm="..\\x.png"), "use forward slashes"),
            (lambda a: a["textures"].update(orm="panel_block_a/sub\\..\\orm.png"), "use forward slashes"),
            (lambda a: a.update(mesh="panel_block_a\\panel_block_a.glb"), "use forward slashes"),
            (lambda a: a.update(lods=["panel_block_a\\panel_block_a_lod1.glb"]), "use forward slashes"),
            # A leading "\" is an absolute path on Windows; it is refused as one everywhere.
            (lambda a: a.update(mesh="\\panel_block_a.glb"), "is not a relative path"),
        )
        for number, (change, text) in enumerate(cases):
            with self.subTest(case=number):
                self.manifest = make_street_test_assets.write_assets(self.root)   # a good manifest for each case
                self.rejects(lambda m, change=change: change(m["assets"][0]), text)

    def test_a_backslash_in_a_sha256_key_is_a_warning_and_the_file_is_not_compared(self):
        key = "panel_block_a\\orm.png"   # one backslash

        def change(m):
            sums = m["assets"][0]["sha256"]
            sums[key] = "0" * 64   # wrong digest: a compared entry would add a mismatch line
            del sums["panel_block_a/orm.png"]
        self.rewrite(change)
        assets, warnings = street_manifest.load(self.root)
        self.assertEqual(len(assets), 3)
        # One warning, for the key. orm.png is then a file with no checksum listed, which is not a warning
        # (test_no_checksums_is_fine), and its digest is not compared (no "sha256 of ..." line).
        # The message shows the key as its repr (the backslash doubled), so the expected line is built the same way.
        self.assertEqual(warnings, [f"asset panel_block_a: sha256 entry {key!r} has a backslash: "
                                    "use forward slashes (not compared)"])

    def test_dots_that_stay_inside_are_allowed(self):
        self.rewrite(lambda m: m["assets"][0].update(mesh="panel_block_b/../panel_block_a/panel_block_a.glb"))
        assets, _ = street_manifest.load(self.root)
        self.assertTrue(assets[0]["mesh"].endswith("panel_block_a.glb"))

    def test_rejects_missing_files(self):
        os.remove(os.path.join(self.root, "panel_block_b", "normal.png"))
        with self.assertRaises(street_manifest.ManifestError) as caught:
            street_manifest.load(self.root)
        self.assertIn("textures.normal", str(caught.exception))
        self.assertIn("is missing", str(caught.exception))

    def test_rejects_missing_manifest_and_bad_json(self):
        os.remove(os.path.join(self.root, "manifest.json"))
        with self.assertRaises(street_manifest.ManifestError):
            street_manifest.load(self.root)
        with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        with self.assertRaises(street_manifest.ManifestError) as caught:
            street_manifest.load(self.root)
        self.assertIn("is not JSON", str(caught.exception))

    def test_reads_a_manifest_by_file_name(self):
        shutil.move(os.path.join(self.root, "manifest.json"), os.path.join(self.root, "manifest_fragment.json"))
        with self.assertRaises(street_manifest.ManifestError):
            street_manifest.load(self.root)   # the default name is gone
        assets, _ = street_manifest.load(self.root, "manifest_fragment.json")
        self.assertEqual(len(assets), 3)

    def test_rejects_a_file_name_that_is_not_a_plain_json_name(self):
        for bad in ("../manifest.json", "sub/manifest.json", "sub\\manifest.json", "manifest.txt", "", ".json", 7,
                    "manifest.json\n"):
            with self.assertRaises(street_manifest.ManifestError, msg=repr(bad)):
                street_manifest.load(self.root, bad)

    def test_rejects_bad_fields(self):
        self.rejects(lambda m: m["assets"][0].update(id="Panel A"), "assets[0].id")
        self.rejects(lambda m: m["assets"][0].update(id="../x"), "assets[0].id")
        self.rejects(lambda m: m["assets"][0].update(id="panel_block_b"), "appears twice")
        self.rejects(lambda m: m["assets"][0].update(id="panel_block_a", mesh="panel_block_a/base_color.png"),
                     "is not one of .fbx, .glb")
        self.rejects(lambda m: m["assets"][0].update(mesh="panel_block_a/panel_block_a.glb", collision="hull"),
                     "collision")
        self.rejects(lambda m: m["assets"][0].update(collision="box", place=[{"x": 1, "y": 2}]), "place[0].yaw_deg")
        self.rejects(lambda m: m["assets"][0].update(place=[{"x": "1", "y": 2, "yaw_deg": 0}]), "place[0].x")
        self.rejects(lambda m: m["assets"][0].update(place={"x": 1}), "place: expected a list")
        self.rejects(lambda m: m["assets"][0].update(place=[], size_m=[1, 2]), "size_m")
        self.rejects(lambda m: m["assets"][0].update(size_m=[1, 0, 2]), "above 0")
        self.rejects(lambda m: (m["assets"][0].update(size_m=[1, 1, 1]), m["assets"][0]["textures"].pop("orm")),
                     "textures.orm is missing")
        self.rejects(lambda m: m.update(assets={}), "assets: expected a list")

    def test_place_is_required_but_may_be_empty(self):
        self.rewrite(lambda m: m["assets"][0].update(place=[]))
        self.assertEqual(street_manifest.load(self.root)[0][0]["place"], [])
        self.rejects(lambda m: m["assets"][0].pop("place"), "place: expected a list")

    def test_optional_keys_may_be_left_out(self):
        def change(m):
            for asset in m["assets"]:
                for key in ("lods", "size_m", "sha256"):
                    asset.pop(key, None)
                asset["textures"].pop("masks", None)
        self.rewrite(change)
        assets, warnings = street_manifest.load(self.root)
        self.assertEqual(warnings, [])
        for asset in assets:
            self.assertEqual((asset["lods"], asset["size_m"], asset["sha256"]), ([], None, {}))
            self.assertNotIn("masks", asset["textures"])

    def test_required_keys_may_not_be_left_out(self):
        for key in ("id", "mesh", "textures", "collision", "place"):
            with self.subTest(key=key):
                self.setUp()
                self.rewrite(lambda m, key=key: m["assets"][1].pop(key))
                with self.assertRaises(street_manifest.ManifestError):
                    street_manifest.load(self.root)

    def test_checksum_mismatch_is_a_warning(self):
        path = os.path.join(self.root, "panel_block_a", "orm.png")
        with open(path, "ab") as f:
            f.write(b"changed")
        assets, warnings = street_manifest.load(self.root)
        self.assertEqual(len(assets), 3)
        self.assertEqual(len(warnings), 1)
        self.assertIn("panel_block_a/orm.png", warnings[0])

    def test_no_checksums_is_fine(self):
        def change(m):
            for asset in m["assets"]:
                asset.pop("sha256")
        self.rewrite(change)
        self.assertEqual(street_manifest.load(self.root)[1], [])


class BaseLevelTest(unittest.TestCase):
    """base_z_m: where an asset's lowest point is when it is not z = 0 (the barriers on the sunken road, #548)."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.manifest = make_street_test_assets.write_assets(self.root)

    def load_with(self, value):
        if value is not None:
            self.manifest["assets"][0]["base_z_m"] = value
        with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(self.manifest, f)
        return street_manifest.load(self.root)[0][0]

    def test_defaults_to_zero(self):
        self.assertEqual(self.load_with(None)["base_z_m"], 0.0)

    def test_is_read(self):
        self.assertEqual(self.load_with(-0.13)["base_z_m"], -0.13)

    def test_must_be_a_finite_number(self):
        for bad in ("-0.13", None, True, float("inf"), [0.0]):
            with self.subTest(bad=bad):
                self.manifest["assets"][0]["base_z_m"] = bad
                with open(os.path.join(self.root, "manifest.json"), "w", encoding="utf-8") as f:
                    json.dump(self.manifest, f)  # json writes inf as Infinity and reads it back
                with self.assertRaises(street_manifest.ManifestError) as caught:
                    street_manifest.load(self.root)
                self.assertIn("base_z_m", str(caught.exception))

    def test_a_base_at_the_level_is_fine(self):
        self.assertIsNone(street_manifest.base_problem(0.0, 0.0))
        self.assertIsNone(street_manifest.base_problem(0.0, 0.1))
        self.assertIsNone(street_manifest.base_problem(-0.13, -0.13))   # a barrier on the road

    def test_a_barrier_at_zero_is_not_where_the_manifest_says(self):
        # The warning this field exists to stop: the barrier's mesh starts at -0.13, the manifest knows it.
        self.assertIsNotNone(street_manifest.base_problem(0.0, -0.13))
        self.assertIsNone(street_manifest.base_problem(-0.13, -0.13))
        self.assertIn("-0.13", street_manifest.base_problem(0.0, -0.13))

    def test_a_wrong_base_is_still_reported_with_a_level_named(self):
        self.assertIn("not -0.13", street_manifest.base_problem(-0.13, 0.5))
        self.assertIn("not 0.00", street_manifest.base_problem(0.0, 0.5))
        self.assertIsNotNone(street_manifest.base_problem(-0.13, 0.0))   # a level named, the mesh stands at 0


class SizeCheckTest(unittest.TestCase):
    BODY = [45.4, 12.4, 26.7]   # the first panel block's size_m

    def test_no_size_m_is_not_checked(self):
        self.assertIsNone(street_manifest.size_problem(None, (1.0, 2.0, 3.0)))

    def test_accepts_the_body_with_balconies_roof_plant_and_rubble(self):
        self.assertIsNone(street_manifest.size_problem(self.BODY, self.BODY))
        self.assertIsNone(street_manifest.size_problem(self.BODY, (45.46, 14.24, 32.30)))   # whole
        self.assertIsNone(street_manifest.size_problem(self.BODY, (51.53, 26.15, 32.60)))   # fallen corner, rubble

    def test_rejects_a_factor_of_100_either_way(self):
        self.assertIn("x is outside", street_manifest.size_problem(self.BODY, (0.454, 0.124, 0.267)))
        self.assertIn("x is outside", street_manifest.size_problem(self.BODY, (4540.0, 1240.0, 2670.0)))

    def test_rejects_a_quarter_turn_of_a_long_footprint(self):
        self.assertIn("x is outside", street_manifest.size_problem(self.BODY, (14.24, 45.46, 32.30)))
        # The 26 x 13 m house: its short side on the long axis is half of it.
        self.assertIn("x is outside", street_manifest.size_problem([26.0, 13.0, 9.9], (13.0, 26.0, 9.9)))
        # 1.3 to 1: just long enough to tell (10 / 13 is under the lower bound).
        self.assertIn("x is outside", street_manifest.size_problem([13.0, 10.0, 5.0], (10.0, 13.0, 5.0)))

    def test_cannot_tell_a_quarter_turn_of_a_squarish_footprint(self):
        # Documented limit: 1.2 to 1 turned a quarter is within the range on both axes.
        self.assertIsNone(street_manifest.size_problem([12.0, 10.0, 5.0], (10.0, 12.0, 5.0)))

    def test_bounds_are_inclusive_and_each_axis_counts(self):
        low, high = street_manifest.SIZE_RATIO
        self.assertIsNone(street_manifest.size_problem([10.0, 10.0, 10.0], (10.0 * low, 10.0 * high, 10.0)))
        self.assertIn("y is outside", street_manifest.size_problem([10.0, 10.0, 10.0], (10.0, 10.0 * high + 0.1, 10.0)))
        self.assertIn("z is outside", street_manifest.size_problem([10.0, 10.0, 10.0], (10.0, 10.0, 10.0 * low - 0.1)))


class TestAssetsTest(unittest.TestCase):
    def test_glb_is_well_formed_and_sized(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        make_street_test_assets.write_assets(root)
        with open(os.path.join(root, "corner_house", "corner_house.glb"), "rb") as f:
            data = f.read()
        magic, version, length = struct.unpack_from("<4sII", data, 0)
        self.assertEqual((magic, version, length), (b"glTF", 2, len(data)))
        json_length, json_tag = struct.unpack_from("<I4s", data, 12)
        self.assertEqual(json_tag, b"JSON")
        document = json.loads(data[20:20 + json_length])
        position = document["accessors"][0]
        # glTF is Y up: the manifest's (x, y, z) = (26, 13 + 1 porch, 9.9) is (x, z, -y) here.
        size = [position["max"][i] - position["min"][i] for i in range(3)]
        for got, want in zip(size, (26.0, 9.9, 14.0)):
            self.assertAlmostEqual(got, want, places=4)
        self.assertAlmostEqual(position["min"][1], 0.0, places=4)  # pivot at the base
        self.assertEqual(document["accessors"][3]["count"], 72)   # two boxes

    def test_glb_writer_refuses_more_vertices_than_its_indices_can_name(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        boxes = [((0.0, 0.0, 0.5), (1.0, 1.0, 1.0))] * 2731   # 24 vertices each: 65544, one box too many
        with self.assertRaises(ValueError):
            make_street_test_assets.write_glb(os.path.join(root, "big.glb"), boxes)
        make_street_test_assets.write_glb(os.path.join(root, "fits.glb"), boxes[:-1])


if __name__ == "__main__":
    unittest.main()
