"""The cheap projection must retain the timing, coverage and soft margins of the volume."""

import json
from unittest import TestCase

import numpy as np

import armour_sheets as cards


class AirCards(TestCase):
    def test_independent_sources(self):
        grit = cards.active(cards.BURST)
        haze = cards.active(cards.TRAIL)
        self.assertEqual({r[-2] for r in grit}, {0, 1, 2})
        self.assertEqual({r[-2] for r in haze}, {3})
        pins = json.loads((cards.HERE / "armour_sheets.json").read_bytes())
        self.assertEqual(set(pins), set(cards.CLIPS))
        for key, src in [(cards.BURST, grit), (cards.TRAIL, haze)]:
            first, last, span = cards.CLIPS[key]
            self.assertTrue(all(first <= r[0] < last for r in src))
            r = pins[key]
            self.assertFalse(r["loop"])
            self.assertEqual(r["span_m"], span)
            self.assertEqual(r["duration_s"], (last - first) / cards.FPS)
            self.assertEqual(r["pivot_uv"], [0.5, 246 / 256])
            self.assertEqual(
                [r["texture"], *r["data_linear"]],
                ["T_" + key + s + ".png" for s in cards.SUFFIXES],
            )
            self.assertEqual(set(r["sha256"]), {r["texture"], *r["data_linear"]})

    def test_interpolate_lights_by_coverage(self):
        empty = np.zeros((1, 1, 7), "f")
        empty[:, :, 1:] = 1
        dark = np.zeros_like(empty)
        dark[0, 0, 0] = 1
        dark[0, 0, 1] = 0.5
        frames = list(cards.tiles(cards.TRAIL, [empty, dark]))
        self.assertEqual(len(frames), 64)
        for i, (_, rlt, bbf) in enumerate(frames[1:], 1):
            self.assertEqual(tuple(rlt[0, 0, :3]), (128, 0, 0))
            self.assertFalse(bbf[0, 0, :3].any())
            self.assertEqual({im[0, 0, 3] for im in frames[i]}, {round(i * 255 / 63)})

    def test_reject_bad_tile(self):
        base = np.zeros((2048, 2048, 4), np.uint8)

        def dot(i, x=80, y=86, value=170):
            row, col = divmod(i, 8)
            base[row * 256 + y, col * 256 + x, 3] = value

        for i in range(1, 60):
            dot(i)
        images = [base] * 3
        self.assertEqual(cards.inspect(images)["active"], [1, 59])
        for err in [(0,), (63,), (29, 4), (29, 80, 253), (34, 80, 86, 0)]:
            with self.subTest(err=err):
                saved = base[..., 3].copy()
                dot(*err)
                with self.assertRaises(ValueError):
                    cards.inspect(images)
                base[..., 3] = saved
        bad = base.copy()
        bad[2, 3, 3] = 14
        with self.assertRaisesRegex(ValueError, "opacity"):
            cards.inspect([base, bad, base])
