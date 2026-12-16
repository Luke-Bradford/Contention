"""CPU checks. No Blender install or private model required."""

from itertools import product
from pathlib import Path
import sys
from unittest import TestCase

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aftermath_motion import drape, sample
from mobility import CONTACT, COUNT, FALLEN, SETTLE, evaluate, verify


class Court(TestCase):
    def test_surface_texture(self):
        from aftermath_scars import EDGE, scars

        mask = scars()
        self.assertEqual(mask.shape, (EDGE, EDGE, 3))
        self.assertTrue(np.isfinite(mask).all() and mask.max() <= 1 and mask.min() >= 0)
        self.assertTrue((mask.max((0, 1)) > 0.8).all())
        self.assertFalse(
            mask[:10].any()
            or mask[-10:].any()
            or mask[:, :10].any()
            or mask[:, -10:].any()
        )
        self.assertLess(mask[:, :, 1].sum(), mask[:, :, 0].sum())
        self.assertLess(mask[:, :, 0].sum(), mask[:, :, 2].sum())

    def test_patch_replaces_depth_without_shifting_the_rest(self):
        from aftermath_compose import splice

        plate = np.zeros((6, 9, 3), "u1"), np.full((6, 9), 8.0)
        patch = np.full((2, 4, 3), 255, "u1"), np.full((2, 4), 4.0)
        region = (3, 1, 4, 2)
        alpha = np.ones((2, 4, 1)) * 0.5
        colour, z = splice(plate, patch, region, alpha)
        self.assertEqual(colour.sum(), 128 * 2 * 4 * 3)
        self.assertEqual(z[1, 3], 4)
        self.assertEqual(z[3, 3], 8)
        with self.assertRaises(ValueError):
            splice(plate, patch, (3, 1, 3, 2), alpha)

    def test_landing_mix_leaves_other_cues_alone(self):
        from vale_take_sound import retime, N, FPS, RATE
        from aftermath_clock import MIX_IN, MIX_OUT

        a = np.ones((N, 2), "<i2") * 18000
        b = -a
        mix = retime(a, b)
        n = RATE // FPS
        middle = np.s_[(MIX_IN + 1) * n : (MIX_OUT - 1) * n]
        np.testing.assert_array_equal(mix[: MIX_IN * n], a[: MIX_IN * n])
        np.testing.assert_array_equal(mix[middle], b[middle])
        np.testing.assert_array_equal(mix[MIX_OUT * n :], a[MIX_OUT * n :])

    def test_guide_enforces_the_landing_window(self):
        from unittest.mock import patch
        from aftermath_clock import MIX_IN, MIX_OUT, START, END
        from junction_audio import RATE, FPS, N
        import aftermath_compose as film

        earlier = np.zeros((N, 2), dtype="<i2")
        n = RATE // FPS
        first, stop = MIX_IN * n, MIX_OUT * n

        def read(pcm):
            with (
                patch.object(film, "verify"),
                patch.object(film, "audio", side_effect=[pcm, earlier]),
            ):
                return film.guide(Path("Aftermath"), 40)

        with self.assertRaises(ValueError):
            read(earlier.copy())
        valid = earlier.copy()
        valid[first + 1, 0] = 42
        valid[stop - 1, 1] = 17
        np.testing.assert_array_equal(read(valid), valid[START * n : END * n])
        for index in (first - 1, stop):
            bad = valid.copy()
            bad[index, 1] = 99
            with self.assertRaises(ValueError):
                read(bad)

    def test_depth_at_join_and_on_the_border(self):
        from aftermath_compose import check_depth

        base = np.ones((9, 8))
        revised = base.copy()
        weight = base.copy()
        weight[:1] = 0.5
        check_depth(CONTACT, base, revised, weight)
        with self.assertRaises(ValueError):
            check_depth(SETTLE, base, revised, weight)
        revised[4, 4] = 2
        check_depth(SETTLE, base, revised, weight)
        with self.assertRaises(ValueError):
            check_depth(CONTACT, base, revised, weight)
        revised[0, 3] = 0.5
        with self.assertRaises(ValueError):
            check_depth(SETTLE, base, revised, weight)

    def test_stale_views_and_background(self):
        from aftermath_review import compare

        blank = np.full((720, 1280), 70, "f")
        row = [blank.copy() for _ in range(4)]
        for img, brightness in zip(row, (58, 70, 39, 64), strict=True):
            img[210:470, 514:770] = brightness
        compare(row, 40, "bend")
        with self.assertRaises(ValueError):
            compare(row[:3] + row[:1], 40, "bend")
        row[1][:100] += 7
        with self.assertRaises(ValueError):
            compare(row, 40, "bend")

    def test_both_replay_cues_and_final_change(self):
        from aftermath_review import check_movie
        from junction_clock import trace
        from junction_review import screen
        from aftermath_clock import START, END, LEAD_XYZ

        (event,) = [e for e in trace() if e["contact"] == CONTACT]
        for height in (40, 150):
            frames = np.zeros((END - START, 180, 320), "f")
            x, y = screen(LEAD_XYZ, height)
            frames[-1, y - 20 : y + 20, x - 20 : x + 20] = 50
            for cue, where in (("departure", "from_m"), ("contact", "to_m")):
                with self.assertRaises(ValueError):
                    check_movie(frames, height)
                x, y = screen(event[where], height)
                frames[event[cue] - START, y, x] = 80
            check_movie(frames, height)
            frames[-1] = 0
            with self.assertRaises(ValueError):
                check_movie(frames, height)

    def test_approved_gallery_only(self):
        from aftermath_clock import FILES
        from aftermath_review import page

        pins = {n: "a" * 64 for n in FILES}
        data = page(pins)
        self.assertEqual(data.count(b'href="index.html"'), 3)
        self.assertIn(b"const afterMedia=", data)
        self.assertNotIn(b"__MEDIA__", data)
        for m in (dict(pins, other="3" * 64), dict(pins, **{"40.mp4": "bad"}), {}):
            with self.assertRaises(ValueError):
                page(m)

    def test_clock_and_release_names(self):
        from aftermath_clock import START, END, PATCH, ANGLES, STILLS, FILES
        from junction_clock import REGION, FPS

        self.assertEqual(END - START, FPS * 3)
        self.assertLess(START, CONTACT)
        self.assertGreater(END, SETTLE)
        self.assertEqual(len(ANGLES), 3)
        self.assertEqual(len(STILLS), 48)
        self.assertEqual(FILES - STILLS, {"40.mp4", "150.mp4"})
        x, y, w, h = PATCH[150]
        a, b, c, d = REGION
        self.assertTrue(a <= x < x + w <= a + c and b <= y < y + h <= b + d)


class Rest(TestCase):
    @staticmethod
    def grade(x, y):
        return x * 0.007 - y * 0.012

    @classmethod
    def setUpClass(cls):
        p = np.zeros((COUNT, 3))
        p[:, 0] = 3.17 - 0.16854 * (np.arange(COUNT) - 35)
        p[:, 1:] = [-1.51, 1.32]
        corners = np.array(
            list(product((-0.08, 0.08), (-0.264, 0.264), (-0.047, 0.047)))
        )
        cls.rest = p[:, None] + corners[np.arange(60) % 8]
        cls.paths = drape(cls.rest, cls.grade)

    def test_release_and_seat(self):
        initial = self.rest[list(FALLEN)] + [sample(CONTACT), 0, 0]
        np.testing.assert_allclose(
            evaluate(self.rest, self.paths, CONTACT), initial, atol=1e-7
        )
        for f in range(CONTACT, SETTLE + 1):
            pose = evaluate(self.rest, self.paths, f)
            np.testing.assert_allclose(
                pose[0, :8].mean(0),
                self.rest[FALLEN[0], :8].mean(0) + [sample(f), 0, 0],
                atol=1e-6,
            )
            self.assertGreater(
                (pose[:, :, 2] - self.grade(pose[:, :, 0], pose[:, :, 1])).min(), 0
            )

    def test_both_strips_grounded_without_flattening(self):
        for t, path in self.paths:
            self.assertTrue(CONTACT < t < SETTLE)
            self.assertEqual(len(path), SETTLE - CONTACT + 1)
            for _, rotation in path:
                np.testing.assert_allclose(np.linalg.det(rotation), 1, atol=1e-7)
        pose = evaluate(self.rest, self.paths, SETTLE)
        gap = (pose[:, :, 2] - self.grade(pose[:, :, 0], pose[:, :, 1])).min(axis=1)
        self.assertGreater(gap[0], 1.0)
        self.assertLess(gap[15:].max(), 0.015)
        self.assertGreater(np.ptp(pose[16:, :8, 1].mean(axis=1)), 0.25)
        np.testing.assert_array_equal(
            pose, evaluate(self.rest, self.paths, SETTLE + 1800)
        )

    def test_refuse_bad_mesh_or_unknown_export(self):
        for points in (self.rest[:2], self.rest * np.nan, np.zeros_like(self.rest)):
            with self.assertRaises(ValueError):
                drape(points, self.grade)
        with self.assertRaises(ValueError):
            verify(Path("."), variant="other")
