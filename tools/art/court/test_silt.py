"""Wet tracks stay inside the original paint and off the paved road."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from silt import apply, export, measure, publish, surfaces, wheel_paths
from silt_inputs import HERE, pair, textures


class WetTracks(unittest.TestCase):
    def test_retry_after_failed_second_encode(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            dest = root / "result"
            good = np.full((5, 5, 3), 103, dtype="uint8")
            bad = np.zeros((1, 1, 9), dtype="uint8")
            with self.assertRaises(TypeError):
                publish(dest, {}, good, bad)
            self.assertEqual(list(root.iterdir()), [])
            publish(dest, {}, good, good)
            record = json.loads((dest / "ground.json").read_bytes())
            self.assertEqual(set(record), {"albedo", "substrate"})
            for row in record.values():
                self.assertEqual(sha256((dest / row["file"]).read_bytes()).hexdigest(), row["sha256"])
            with self.assertRaises(FileExistsError):
                publish(dest, {}, good, good)

    def test_export_record(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            source = root / "map.json"
            plan = b'{"terrain":[{"class":"track","id":"test_lane","line":[[0,3],[6,3]]}]}\n'
            source.write_bytes(plan)
            map_pin = sha256(plan.replace(b"\n", b"\r\n")).hexdigest()
            image = np.full((24, 24, 3), 103, dtype="uint8")
            original, edge_kit, result = root / "prior", root / "masks", root / "result"
            publish(edge_kit, {}, image, image)
            marks = json.loads((edge_kit / "ground.json").read_bytes())["albedo"]
            edges = edge_kit / "edges.json"
            edges.write_bytes(json.dumps({"edges": marks}).encode())
            edge_pin = sha256(edges.read_bytes()).hexdigest()
            publish(original, {"edge_sha256": edge_pin, "map_sha256": map_pin}, image, image)
            (root / "furrow_release.json").write_bytes((original / "ground.json").read_bytes())
            with patch("silt.__file__", str(root / "silt.py")), patch("silt.SIZE", 24):
                export(edge_kit, original, source, result)
                record = json.loads((result / "ground.json").read_bytes())
                self.assertEqual(record["map_sha256"], map_pin)
                self.assertEqual(record["edge_sha256"], edge_pin)
                self.assertEqual(record["channels"], ["roughness", "soil", "moisture"])
                self.assertEqual((record["origin"], record["pixels_per_m"]), ("southwest", 4))
                source.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    export(edge_kit, original, source, root / "wrong_map")
                source.write_bytes(plan)
                edges.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    export(edge_kit, original, source, root / "wrong_edges")

    def test_worktree_and_recipe(self):
        # Simulate an external asset store and compare with an explicitly selected source root.
        with TemporaryDirectory() as name:
            root = Path(name)
            source = root / "source"
            plan = source / "data/maps/brodek_vale/map.json"
            plan.parent.mkdir(parents=True)
            plan.write_bytes(b"test")
            old, new = root / "a", root / "b"
            with patch("silt_inputs.textures") as read:
                pair(old, new, repo=source)
                self.assertEqual(read.call_count, 2)
                for call in read.call_args_list:
                    self.assertEqual(call.args[2], (sha256(b"test").hexdigest(),))

        recipe = json.loads((HERE / "silt_recipe.json").read_bytes())
        self.assertEqual(set(recipe["source_lf_sha256"]), {
            "silt.py", "furrow.py", "vale_ground.py", "vale_edges.py", "vale_map_digest.py",
            "furrow_release.json", "silt_release.json",
        })
        for name, pin in recipe["source_lf_sha256"].items():
            raw = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(sha256(raw).hexdigest(), pin, name)

    def test_mismatched_input(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            release = root / "release.json"
            record = root / "ground.json"
            info = {"map_sha256": "test"}
            for key in ("albedo", "substrate"):
                data = key.encode()
                path = root / (key + ".png")
                path.write_bytes(data)
                info[key] = {"file": path.name, "sha256": sha256(data).hexdigest()}
            release.write_text(json.dumps(info))
            record.write_bytes(release.read_bytes())
            self.assertEqual(set(textures(root, release, ["test"])), {"albedo", "substrate"})
            with self.assertRaisesRegex(ValueError, "release.json"):
                textures(root, release, ["different"])
            record.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "release.json"):
                textures(root, release, ["test"])
            record.write_bytes(release.read_bytes())
            for key in ("albedo", "substrate"):
                path = root / info[key]["file"]
                path.write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, key):
                    textures(root, release, ["test"])
                path.write_bytes(key.encode())
            info["albedo"]["file"] = "../outside.png"
            record.write_text(json.dumps(info))
            release.write_bytes(record.read_bytes())
            with self.assertRaisesRegex(ValueError, "Outside package"):
                textures(root, release, ["test"])

    def test_clipped_projection(self):
        # A join crosses the 6 m bin edge. Duplicate survey points add no length.
        points = np.array([[5., 1.], [6., -1.], [9., 7.], [2., 1.], [6.01, 4.5]])
        bend = np.array([[3., 0.], [6., 0.], [6., 0.], [6., 4.]])
        d = measure(points, [bend], reach=3)
        np.testing.assert_allclose(d, [1, 1, 3, np.sqrt(2), np.hypot(.01, .5)])
        np.testing.assert_allclose(measure(points, [bend[::-1]], reach=3), d)
        np.testing.assert_equal(measure(points, []), np.full(5, 2.2))
        self.assertEqual(measure(points[:0], [bend]).size, 0)

    def test_vale_curves(self):
        root = Path(__file__).resolve().parents[3]
        world = json.loads((root / "data/maps/brodek_vale/map.json").read_bytes())
        centres, tracks, roads = wheel_paths(world)
        self.assertEqual((len(centres), len(tracks), len(roads)), (24, 48, 1))
        # Unreal ground review on the two sections around strip_11.
        pits = np.array([(341.3, 780.6), (344.1, 780.6), (347.8, 784.), (348.8, 782.4), (360.3, 785.),
                         (381.8, 791.4), (399.8, 794.1), (411.6, 795.9), (427.9, 800.6), (429.5, 800.6)])
        self.assertLess(measure(pits, tracks).max(), .4)
        self.assertGreater(measure(pits, roads, 4.).min(), 3.7)

    def test_lane_only(self):
        world = {"terrain": [
            {"id": "test_lane", "class": "track", "line": [[.5, 6], [27, 6]]},
            {"id": "main_road", "class": "road", "line": [[10, 0], [10, 14]]},
        ]}
        marks = np.zeros((56, 112, 3), dtype="uint8")
        marks[14:32, :, 1] = 154
        marks[20:24, 67:80, 2] = 221
        rgb = np.full_like(marks, 97)
        soil = np.full_like(marks, 134)
        counts = apply(world, marks, rgb, soil)
        self.assertGreater(counts["water"], 0)
        self.assertGreater(counts["wheel"], counts["water"])
        self.assertTrue(np.all(soil[..., 2] == 134))
        self.assertTrue(np.all(rgb[:, 32:48] == 97))
        self.assertTrue(np.all(soil[:, 32:48] == 134))
        self.assertTrue(np.all(rgb[marks[..., 1] == 0] == 97))
        self.assertTrue(np.all(soil[marks[..., 1] == 0] == 134))

    def test_wet_edges_and_irregular_dry_runs(self):
        n = 320
        p = np.column_stack((np.arange(n) * .25, np.full(n, 800.)))
        depth = np.full(n, .82)
        dry = surfaces(p, depth, np.zeros(n), np.zeros(n))
        wet = surfaces(p, depth, np.zeros(n), np.ones(n))
        shoulder = surfaces(p, depth, np.full(n, .72), np.ones(n))
        self.assertLess(wet[1][:, 0].mean(), dry[1][:, 0].mean())
        # Even continuous strong paint has dry interruptions along a wheel.
        self.assertGreater((wet[3] < .1).mean(), .05)
        self.assertGreater((wet[3] > .8).mean(), .5)
        self.assertTrue(np.all(shoulder[3] == 0))
        self.assertTrue(np.all(shoulder[2] == 0))
        self.assertGreater(np.ptp(dry[2]), .5)
        self.assertGreater(np.ptp(dry[0][:, 0]), 30)
