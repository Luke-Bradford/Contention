"""Portable timing checks. Run exchange_tracks in Blender for the actual foley contacts."""

from copy import deepcopy
import json
import math
from unittest import TestCase

import numpy as np

from bodywork_rules import FPS, HIT
from exchange_audio import mix, SAMPLES, RATE, STEMS
from exchange_check import HERE, cue_sheet
from exchange_timing import (
    COUNT,
    CONTACTS,
    DIVERGE,
    FIRST,
    FLIGHTS,
    STOP,
    TAKES,
    frame,
    path,
    release,
    travel,
)


def fake(moving):
    # A small known motion with no residual velocity, separate from the animation rig.
    keys = ["mirror", "arch"] if moving else ["mirror", "arch", "door"]
    ref = {key: [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]] for key in keys}
    data = dict(
        presentation_only=True,
        take="moving" if moving else "stopped",
        first_frame=0,
        fps=FPS,
        body=[],
        pieces={},
        cues=[
            dict(
                departure=f - d - FIRST,
                contact=f - FIRST,
                visible_on="road" if moving and f == STOP else "truck",
            )
            for f, d in zip(CONTACTS, FLIGHTS, strict=True)
        ],
    )
    for i in range(COUNT):
        x, y, z, *_ = path(frame(i), moving)
        data["body"].append([y, -x, z, 0.0, 0.0, 0.0, 1.0])
    for key in keys:
        start = HIT[key]
        rows = [
            [0.0, -release(frame(i), start, moving), 0.0, 0.0, 0.0, 0.0, 1.0]
            for i in range(start - FIRST, COUNT)
        ]
        data["pieces"][key] = dict(
            release=start - FIRST, land=start - FIRST + 18, poses=rows
        )
    return data, ref


class Exchange(TestCase):
    def test_frame_clock(self):
        self.assertEqual(COUNT / FPS, 7.5)
        self.assertEqual(DIVERGE, 58)
        self.assertEqual([f - FIRST for f in CONTACTS], [40, 57, 73])
        self.assertEqual(
            [f - d - FIRST for f, d in zip(CONTACTS, FLIGHTS, strict=True)],
            [38, 55, 70],
        )
        for index in [-1, COUNT]:
            with self.assertRaises(ValueError):
                frame(index)

    def test_matching_approach_then_separate(self):
        for i in range(DIVERGE):
            self.assertEqual(path(frame(i), False), path(frame(i), True))
        for i in range(STOP - FIRST, COUNT):
            self.assertEqual(travel(frame(i), False), 0)
        survivor = [path(frame(i), True) for i in range(COUNT)]
        self.assertAlmostEqual(survivor[-1][0], 19)
        self.assertGreater(survivor[-1][1], 12)
        self.assertAlmostEqual(survivor[-1][3], math.pi / 2)
        for a, b in zip(survivor, survivor[1:]):
            self.assertTrue(0 < math.dist(a[:3], b[:3]) < 0.33)
            self.assertLess(abs(b[3] - a[3]), 0.05)
            self.assertLess(abs(b[2] - a[2]), 0.05)

    def test_separated_parts_stay_put(self):
        for moving in (True, False):
            for start in HIT.values():
                self.assertEqual(release(start, start, moving), travel(start, moving))
                self.assertEqual(
                    release(start + 46, start, moving),
                    release(frame(COUNT - 1), start, moving),
                )

    def test_detect_drift_and_bad_cues(self):
        for take in TAKES:
            data, ref = fake(take == "moving")
            cue_sheet(data, ref, take)
            copy = deepcopy(data)
            copy["pieces"]["mirror"]["poses"][-1][0] += 1
            with self.assertRaisesRegex(ValueError, "drifting"):
                cue_sheet(copy, ref, take)
            data["cues"][0]["contact"] -= 1
            with self.assertRaisesRegex(ValueError, "contact"):
                cue_sheet(data, ref, take)

    def test_audio_sources(self):
        files = json.loads((HERE / "exchange_audio.json").read_bytes())
        self.assertEqual(set(files), set(STEMS))
        register = json.loads(
            (HERE.parents[2] / "data/audio_sources.json").read_bytes()
        )["files"]
        allowed = {
            item["set"]
            for item in register
            if item["status"] == "imported" and item["licence"] == "CC0-1.0"
        }
        for stem, digest in files.items():
            self.assertIn(stem.split("/")[2], allowed)
            self.assertRegex(digest, "^[a-f0-9]{64}$")

    def test_audio_sync_and_direction(self):
        a = np.zeros(SAMPLES + RATE)
        a[RATE // 200] = 0.67
        a.flags.writeable = False
        bank = {s: a for s in STEMS}
        for moving in (True, False):
            data, _ = fake(moving)
            for h in (40, 150):
                pcm = mix(data, bank, h)
                self.assertEqual(pcm.shape, (SAMPLES, 2))
                self.assertLessEqual(abs(pcm).max(), 24576)
                for event in data["cues"]:
                    left, right = pcm[event["departure"] * RATE // FPS]
                    self.assertGreater(right, left)
                    left, right = pcm[event["contact"] * RATE // FPS]
                    self.assertGreater(left, right)
                self.assertFalse(pcm[-1].any())
