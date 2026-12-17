"""Public tests for the two roof breaks. No art binaries or Blender required."""

from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
import subprocess
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slate_plan import atlas, coordinates, distance, limits, level, RUNS
from slate_clock import COUNT, CUES, ROOM, stage, scorch, cropped
from slate_verify import HERE, states, timetable, verify_rest
from slate_audio import RATE, landings
from slate_encode import feather, FILES, write_frames, save_movie
from slate_review import page


class Roof(TestCase):
    def test_openings_are_cumulative_and_on_the_same_return(self):
        holes = []
        for second in [False, True]:
            cells = set()
            for row in range(len(RUNS)):
                lo, hi = limits(row, second)
                self.assertTrue(0 < lo < hi < 54)
                self.assertEqual(distance(row, lo - 1, second), 0)
                self.assertEqual(distance(row, hi, second), 0)
                self.assertEqual(hi, limits(row, False)[1])
                for col in range(54):
                    if distance(row, col, second) < 0:
                        cells.add((row, col))
            holes.append(cells)
        self.assertLess(holes[0], holes[1])
        self.assertEqual(list(map(len, holes)), [342, 424])
        for n in [-1, len(RUNS)]:
            with self.assertRaises(ValueError):
                limits(n, True)
        self.assertAlmostEqual(level(4, -1.25) - level(5, -1.25), 0.563)
        self.assertGreater(level(5, -7.34) - level(5, -1.25), 0.1)

    def test_sill_stain_continues_across_face_centres(self):
        # Both triangles share a sill. The original centre test clipped
        # the deposit on the lower triangle along a visible diagonal.
        points = np.array(
            [[8.3, -4.0, 2.7]] * 2
            + [[8.0, -6.8, 4.0], [7.2, -6.8, 4.0], [5.0, 1.0, 7.0]]
        )
        centres = points.copy()
        centres[:2, 2] = [1.9, 3.1]
        uv = coordinates(centres, points, np.eye(3)[[0, 0, 1, 1, 2]])
        np.testing.assert_allclose(uv[0], uv[1])
        self.assertGreater(uv[2, 0], uv[3, 0])
        self.assertTrue(uv[0, 1] < 0.5 < uv[-1, 1])
        self.assertGreater(uv[0, 1], 0.1)

    def test_dust_survives_without_fire(self):
        first, second = atlas(False), atlas(True)
        for a in (first, second):
            self.assertEqual(a.shape, (512, 512, 3))
            self.assertEqual(a.dtype, np.uint8)
            self.assertGreater(a[:, :, 0].mean(), 15)
            self.assertFalse(a[[0, 255, 256, -1]].any())
            self.assertTrue((a[:, :, 2] <= a[:, :, 1]).all())
        self.assertGreater(second[:, :, 0].mean(), first[:, :, 0].mean())
        np.testing.assert_array_equal(first[:, 300:], second[:, 300:])

    def test_no_healing_or_spurious_heat(self):
        self.assertEqual(CUES, (24, 36, 104))
        self.assertEqual(
            [stage(f) for f in range(COUNT)], [0] * 24 + [1] * 12 + [2] * 68 + [3] * 136
        )
        self.assertEqual(
            [cropped(t + i) for t in CUES[::2] for i in range(4)],
            [False, False, False, True] * 2,
        )
        self.assertEqual(scorch(ROOM + 50), 0)
        heat = [scorch(f) for f in range(COUNT)]
        self.assertEqual(heat, sorted(heat))
        self.assertGreater(heat[-1], 0.95)
        for value in (-1, COUNT, True, 1.0):
            with self.assertRaises(ValueError):
                stage(value)


class Film(TestCase):
    def test_open_top_and_covered_cache_boundaries(self):
        for y in (0, 112):
            a = feather(308, y, 96, 96)[..., 0]
            self.assertFalse(a[:, [0, -1]].any())
            self.assertFalse(a[-1].any())
            self.assertEqual(a[0, 45], float(y == 0))
            self.assertEqual(a[45, 45], 1)
            self.assertTrue((np.diff(a[45, :40]) >= 0).all())

    def test_rattle_clock_starts_at_contact(self):
        batches = json.loads((HERE / "slate_motion.json").read_bytes())["batches"]
        bus = np.zeros((RATE * 10, 2))
        landings(bus, batches)
        for frame, batch, end in zip(CUES[1:], batches, [4, 10], strict=True):
            start = round((frame / 24 + min(batch["land_s"])) * RATE)
            self.assertFalse(bus[frame * RATE // 24 : start].any())
            self.assertTrue(bus[start].any())
            self.assertFalse(bus[(end - 1) * RATE : end * RATE].any())

    def test_early_encoder_exit_includes_the_status(self):
        with patch("slate_encode.subprocess.Popen") as launch:
            proc = launch.return_value
            proc.stdin.write.side_effect = BrokenPipeError
            proc.returncode = 19
            with self.assertRaises(subprocess.CalledProcessError) as failed:
                write_frames(["encoder"], [b"first"])
            self.assertEqual(failed.exception.returncode, 19)
            self.assertIsInstance(failed.exception.__cause__, BrokenPipeError)
            proc.returncode = 0
            with self.assertRaises(BrokenPipeError):
                write_frames(["encoder"], [b"second"])

    def test_bad_plate_cannot_replace_a_complete_movie(self):
        def broken():
            yield b"first"
            raise ValueError("Incomplete frame")

        with (
            TemporaryDirectory() as folder,
            patch("slate_encode.subprocess.Popen") as launch,
        ):
            proc = launch.return_value
            proc.returncode = 0
            dest = Path(folder) / "40.mp4"
            dest.write_bytes(b"complete")
            with self.assertRaisesRegex(ValueError, "Incomplete frame"):
                save_movie(["encoder"], broken(), dest)
            proc.stdin.write.assert_called_once_with(b"first")
            self.assertEqual(dest.read_bytes(), b"complete")
            self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_player_requires_all_comparisons(self):
        pins = dict.fromkeys(FILES, "1" * 64)
        self.assertEqual(len(pins), 9)
        body = page(pins)
        self.assertEqual(body.count(b'href="index.html"'), 2)
        self.assertIn(b"\nconst slateMedia=", body)
        del pins["previous150.webp"]
        with self.assertRaises(ValueError):
            page(pins)


class Handoff(TestCase):
    def test_mesh_record(self):
        asset = json.loads((HERE / "slate_kit.json").read_bytes())["meshes"]
        parent = json.loads((HERE / "street_release.json").read_bytes())
        states(asset, parent)
        self.assertEqual(len(asset), 8)
        for i, key, value in [
            (0, "wear_uv", 2),
            (3, "parent", "bad"),
            (5, "near", "wrong"),
            (6, "mask", "wrong"),
            (7, "triangles", 50000),
        ]:
            bad = deepcopy(asset)
            bad[i][key] = value
            with self.assertRaises(ValueError):
                states(bad, parent)
        with self.assertRaisesRegex(ValueError, "Missing roof"):
            states(asset[:-1], parent)

    def test_distant_settled_groups_match_the_motion(self):
        report = json.loads((HERE / "slate_cost.json").read_bytes())
        info = json.loads((HERE / "slate_motion.json").read_bytes())
        proxies = json.loads((HERE / "slate_rest.json").read_bytes())["meshes"]
        verify_rest(proxies, info)
        for k, v in [("triangles", 5148), ("at_rest", []), ("slots", ["wrong"])]:
            wrong = deepcopy(proxies)
            wrong[-1][k] = v
            with self.assertRaisesRegex(ValueError, "resting state"):
                verify_rest(wrong, info)
        for height in ("40", "150"):
            for b in report[height]:
                samples = b["active_group_px"]
                self.assertEqual(len(samples), info["samples"])
                self.assertEqual(samples[-2], samples[-1])
                self.assertGreater(max(samples), samples[-1])
                if height == "150":
                    p = b["rest"]
                    self.assertEqual(
                        p["lost_px"] + p["matched_px"], b["all_settled_px"]
                    )
                    self.assertGreater(p["matched_px"], 0.95 * b["all_settled_px"])
        angles = report["far_rotations_deg"]
        self.assertEqual(set(angles), {str(i) for i in range(45, 360, 45)})
        for records in angles.values():
            self.assertEqual(len(records), 2)
            for b in records:
                self.assertLess(b["lost_px"] + b["added_px"], 20)

    def test_tile_motion(self):
        info = json.loads((HERE / "slate_motion.json").read_bytes())
        timetable(info)
        self.assertEqual(
            [b["vertices"] for b in info["batches"]], [(342 + 5) * 8, 82 * 8]
        )
        for i, key, value in [
            (0, "size", [1024, 118]),
            (0, "rows_per_sample", 2),
            (1, "land_s", []),
            (0, "max_error_m", float("nan")),
            (1, "max_error_m", 0.01),
        ]:
            wrong = deepcopy(info)
            wrong["batches"][i][key] = value
            with self.assertRaisesRegex(ValueError, "table"):
                timetable(wrong)
        for v in [-1, float("inf"), 1.75]:
            wrong = deepcopy(info)
            wrong["batches"][0]["land_s"][0] = v
            with self.assertRaisesRegex(ValueError, "table"):
                timetable(wrong)
