"""Public regressions for the upper plume. No private renders required."""

from hashlib import sha256
from math import pi
from pathlib import Path
import json
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_fire import HERE
from smoke_cells import pack
from smoke_check import check_near
from smoke_cut import table, layout
from smoke_bounds import contains, MIPS, area
import smoke_light as sky
from smoke_stage import (
    Receivers,
    packets,
    shadow,
    FLOW,
    check_plate,
    registration,
    EMISSIONS,
    emissions,
)
from smoke_review import player, earlier, difference, controls
from fire_review import previous, player as old_player


class Sheet(TestCase):
    def test_pair_and_lifecycle(self):
        frames = np.zeros((64, 128, 128, 7), np.uint8)
        for i, cell in enumerate(frames):
            j = i % 16
            cell[32:88, 26 + j * 2 : 69 + j * 2] = [5, 25, 70, 120, 140, 188, 221]
        a, b = pack(frames)
        self.assertEqual(a[2 * 128 + 55, 128 + 70].tolist(), [5, 25, 70, 221])
        self.assertEqual(b[7 * 128 + 55, 7 * 128 + 93].tolist(), [120, 140, 188, 221])
        self.assertLess(
            sky.validate(frames[..., [0, 1, 2, 6]], frames[..., 3:])["area_fraction"],
            1.0,
        )
        for k in range(4):
            self.assertEqual(sky.motion(k, 0.0), (16 * k, 0))
            self.assertEqual(sky.motion(k, 1.0), (16 * k + 14, 1))
            self.assertEqual(sky.motion(k, 0.5), (16 * k + 7, 0.5))
        for k, t in [
            (4, 0),
            (-1, 1),
            (1.0, 0.5),
            (0, -0.05),
            (0, 1.01),
            (2, float("nan")),
        ]:
            with self.assertRaises(ValueError):
                sky.motion(k, t)

    def test_interval_mesh_covers_filter_and_stops_at_sequence_edge(self):
        masks = np.zeros((64, 128, 128), np.uint8)
        for i, plane in enumerate(masks):
            plane[24:70, 32:77] = 229
            plane[75 + 2 * (i % 4), 90 if i % 2 else 17] = 1
        points = table(masks).reshape(64, 12, 2) / 255
        for j, poly in enumerate(points):
            if j % 16 == 15:
                np.testing.assert_array_equal(poly, points[j - 1])
                continue
            self.assertTrue(0 < area(poly) < 0.65)
            y, x = np.nonzero(masks[j : j + 2].max(axis=0))
            for step in MIPS:
                centres = (np.stack([x, y], axis=1) // step + 0.5) * step
                probes = centres[:, None, :] + step * np.array(
                    [[-1, -1], [1, -1], [1, 1], [-1, 1]]
                )
                self.assertTrue(contains(poly, probes.reshape(-1, 2) / 128))
        with self.assertRaises(ValueError):
            table(masks[:-1])

    def test_full_resolution_lookup_preserves_faint_pair_at_mip_zero(self):
        self.assertEqual(layout(True)[3], (1,))
        self.assertEqual(layout(False)[3], MIPS)
        masks = np.zeros((64, 128, 128), np.uint8)
        masks[:, 34:85, 27:91] = 200
        masks[::2, 17, 21] = 1
        masks[1::2, 98, 100] = 1
        close = table(masks, steps=(1,)).reshape(64, 12, 2) / 255
        general = table(masks).reshape(64, 12, 2) / 255
        y, x = np.nonzero(masks[:2].max(axis=0))
        probes = (
            np.stack([x, y], axis=1)[:, None, :]
            + 0.5
            + np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
        ).reshape(-1, 2) / 128
        check_near(general, close)
        with self.assertRaisesRegex(ValueError, "row 0"):
            check_near(general, general)
        escaped = close.copy()
        escaped[-1, :, 0] += 0.25
        with self.assertRaisesRegex(ValueError, "row 63"):
            check_near(general, escaped)
        for small, wide in zip(close, general, strict=True):
            self.assertTrue(contains(small, probes))
            self.assertLess(area(small), area(wide))
        with self.assertRaisesRegex(ValueError, "filter"):
            table(masks, steps=(4,))

    def test_bad_coverage_light_and_motion(self):
        a = np.full((64, 128, 128, 4), 125, np.uint8)
        b = a.copy()
        with self.assertRaisesRegex(ValueError, "static"):
            sky.validate(a, b)
        b[4, 5, 6, 3] = 180
        with self.assertRaisesRegex(ValueError, "registration"):
            sky.validate(a, b)
        b[4, 5, 6, 3] = 0
        with self.assertRaisesRegex(ValueError, "Unassociated"):
            sky.validate(a, b)
        b[4] = a[4]
        b[1, :, :, 2] = 0
        with self.assertRaisesRegex(ValueError, "Empty"):
            sky.validate(a, b)
        with self.assertRaises(ValueError):
            pack(a)

    def test_rotated_light_and_transparent_edge(self):
        x, y, z = np.eye(3)
        c = SimpleNamespace(sun=x, right=x, up=y, back=z)
        for t, j in [(0, 0), (pi, 1), (pi / 2, 2), (-pi / 2, 3)]:
            np.testing.assert_allclose(sky.sunlight(c, t), np.eye(6)[j], atol=1e-6)
        for sign, j in [(-1, 4), (1, 5)]:
            c.sun = z * sign
            np.testing.assert_allclose(sky.sunlight(c, 0.8), np.eye(6)[j], atol=1e-6)
        c.sun = x
        field = np.zeros((64, 1, 1, 7), "f")
        field[1, 0, 0, [0, 6]] = 1
        self.assertFalse(sky.light(field, 0, 0, c, 0).any())
        lit = sky.light(field, 0, 1 / 15, c, 0)
        edge = sky.light(field, 0, 0.5 / 15, c, 0)
        np.testing.assert_allclose(edge, lit * 0.5)
        self.assertGreater(edge[0, 0, 0], sky.light(field, 0, 0.5 / 15, c, pi)[0, 0, 0])


class Street(TestCase):
    def test_cannot_pair_another_depth_or_lighting_plate(self):
        with self.assertRaises(ValueError):
            registration(Path("."), 5)
        pins = json.loads((HERE / "smoke_sun.json").read_bytes())
        with patch("smoke_stage.registration", return_value=pins["40"]):
            check_plate(Path("."), 40)
            with self.assertRaisesRegex(ValueError, "basis"):
                check_plate(Path("."), 150)
        for field in ("scene.json", "coldDepth.npy", "sun.npy", "coldImage.npy"):
            with patch(
                "smoke_stage.registration", return_value={**pins["40"], field: "stale"}
            ):
                with self.assertRaisesRegex(ValueError, "basis"):
                    check_plate(Path("."), 40)

    def test_births_do_not_depend_on_queries_or_a_new_clip_duration(self):
        times = [e[0] for e in EMISSIONS]
        np.testing.assert_allclose(times, np.arange(53) * 0.4 - 11)
        a = list(packets(np.zeros(3), 4, False))
        list(packets(np.ones(3), 8, True))
        for (p, *s), (q, *t) in zip(a, packets(np.zeros(3), 4, False), strict=True):
            np.testing.assert_array_equal(p, q)
            self.assertEqual(s, t)
        with patch("smoke_stage.SECONDS", 9):
            with self.assertRaisesRegex(ValueError, "schedule"):
                tuple(emissions())

    def test_check_controls_preserves_sibling_paths_in_rebuild_trees(self):
        root = HERE / "Drift"
        with (
            patch.object(Path, "resolve", autospec=True, side_effect=lambda p, **kw: p),
            patch("smoke_review.review.check_snapshot") as read,
        ):
            controls(root)
            self.assertEqual(
                [call.args[0] for call in read.call_args_list],
                [HERE / "Volume/review", HERE / "Runoff/review"],
            )
            with self.assertRaisesRegex(ValueError, "Expected"):
                controls(HERE / "Wrong")
        with patch.object(Path, "resolve", side_effect=[root, HERE / "Elsewhere"]):
            with self.assertRaisesRegex(ValueError, "Linked"):
                controls(root)

    def test_world_motion_outlives_source(self):
        origin = np.zeros(3)
        change = np.array([7.0, 1.0, -5.0])
        a = list(packets(origin, 7, True))
        b = list(packets(change, 7, False))
        self.assertGreater(len(a), 1)
        for (p, *s), (q, *u) in zip(a, b, strict=True):
            np.testing.assert_allclose(p + change, q)
            self.assertEqual(s, u)
            self.assertGreater(p[2], (0.58 + 7 - 6.72) * FLOW[2])
        self.assertFalse(list(packets(origin, 9.49, True)))

    def test_shadow_stops_at_sunward_surface(self):
        x = np.array([0.0, 0.0, 0.0, 3.0])
        v = shadow(x, 0, np.array([-3.0, 0.0, 3.0, -4.0]), np.zeros(3), 2.0)
        np.testing.assert_allclose(v, [1, 0.5, 0, 0])
        sun = np.array([0.0, 0.0, 1.0])
        c = SimpleNamespace(
            sun=sun,
            eye=np.zeros(3),
            right=np.array([1.0, 0.0, 0.0]),
            up=np.array([0.0, 1.0, 0.0]),
            back=sun,
            depth=np.zeros((1, 1)),
            focal=1000.0,
            cold=np.ones((1, 1, 3), "f"),
            bounds=[],
        )
        c.rgb = c.cold.copy()
        recv = Receivers(c, c.eye, c.cold * 0.6)
        recv.apply(c, [(-sun * 2, 1, 20)])
        np.testing.assert_array_equal(c.rgb, c.cold)
        recv.apply(c, [(sun * 2, 1, 20)] * 5)
        np.testing.assert_allclose(c.rgb, 0.4, atol=1e-6)
        self.assertEqual(c.bounds, [(0, 1, 0, 1)])
        self.assertEqual(json.dumps(c.bounds), "[[0, 1, 0, 1]]")
        with self.assertRaises(ValueError):
            Receivers(c, c.eye, c.cold * 1.1)
        c.sun = FLOW
        with self.assertRaises(ValueError):
            Receivers(c, c.eye, c.cold)

    def test_static_or_shifted_control_fails(self):
        control = np.zeros((256, 160, 380), np.float32)
        with self.assertRaises(ValueError):
            difference(150, control, control)
        shot = control.copy()
        shot[:200:2, 82:141, 310:350] = 25
        difference(150, shot, control)
        shot[-1, 82:141, 310:350] = 220
        with self.assertRaises(ValueError):
            difference(150, shot, control)

    def test_player_keeps_previous_comparison_intact(self):
        old = json.loads((HERE / "fire_review.json").read_bytes())
        self.assertEqual(sha256(old_player(earlier())).hexdigest(), old["html"])
        picked = json.loads((HERE / "smoke_review.json").read_bytes())
        page = player(picked["media"])
        self.assertEqual(sha256(page).hexdigest(), picked["html"])
        self.assertEqual(page.count(b"<video "), 1)
        self.assertEqual(page.count(b'href="index.html"'), 2)
        for rec in (picked["media"], earlier(), previous()):
            for pin in rec.values():
                self.assertEqual(page.count(pin.encode()), 1)
