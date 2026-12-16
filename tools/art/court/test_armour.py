"""Offline checks for a moving shell, the handoff clock and detached pieces."""

from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import armour_motion as motion
import armour_audio as sound
from armour_roll import spin, link_path
from armour_flow import clouds, emitters, START
from exchange_audio import STEMS


def fake():
    kit = json.loads((motion.HERE / "armour_parts.json").read_bytes())
    tracks = {}
    for k, f in motion.RELEASE.items():
        bind = kit["parts"][k]["bind"].copy()
        bind[1] -= motion.travel(f)
        held = bind.copy()
        held[2] = 0.05
        tracks[k] = dict(
            release=f, land=f + 12, poses=[bind] * 12 + [held] * (motion.COUNT - f - 12)
        )
    body = [
        [0, round(-motion.travel(i), 6), 0, 0, 0, 0, 1] for i in range(motion.COUNT)
    ]
    return dict(
        first_frame=0,
        fps=24,
        count=168,
        presentation_only=True,
        loose=tracks,
        body=body,
    ), kit


class Panels(TestCase):
    def test_partition(self):
        groups = motion.partition(10780)
        self.assertEqual(set(groups), {"frame", "rear", "middle", "forward", "lid"})
        self.assertEqual(len(groups["lid"]), 160)
        self.assertEqual(
            sorted(f for g in groups.values() for f in g), list(range(10780))
        )
        with self.assertRaisesRegex(ValueError, "split"):
            motion.partition(7000)

    def test_stop(self):
        path = np.array([motion.travel(i) for i in range(motion.COUNT)])
        self.assertTrue(np.all(np.diff(path[: motion.STOP + 1]) > 0))
        self.assertTrue(
            np.allclose(np.diff(path[: motion.BRAKE + 1]), motion.SPEED / motion.FPS)
        )
        self.assertFalse(path[motion.STOP :].any())
        self.assertLess(path[motion.HITS[-1]], 0)

    def test_release_and_rest(self):
        data, kit = fake()
        parts = kit["parts"]
        self.assertEqual(set(parts), {"frame", "scrape", *motion.RELEASE})
        motion.validate_motion(data, parts)
        for name in motion.RELEASE:
            for i in (0, -1):
                bad = deepcopy(data)
                track = bad["loose"][name]["poses"]
                track[i] = track[i].copy()
                track[i][1] += 0.34
                with self.assertRaisesRegex(ValueError, "Drifting|Discontinuous"):
                    motion.validate_motion(bad, parts)
        data["body"][-1][1] = 1
        with self.assertRaisesRegex(ValueError, "Body travel"):
            motion.validate_motion(data, parts)

    def test_rolling(self):
        # Starting at ground, a positive wheel rotation moves a point backwards.
        np.testing.assert_allclose(
            spin(np.array([0.0, -1.0]), np.zeros(2), np.pi / 2), [-1, 0], atol=1e-6
        )
        angle = np.arange(64) * 2 * np.pi / 64
        centre = 1.5 * np.stack((np.sin(angle), -np.cos(angle)), axis=1)
        corner = np.array(
            [[0.06, 0.035], [-0.06, 0.035], [0.06, -0.035], [-0.06, -0.035]] * 2
        )
        shoes = centre[:, None, :] + corner
        sample = link_path(shoes)
        length = np.linalg.norm(centre[1] - centre[0])
        np.testing.assert_allclose(sample(length * 64), shoes, atol=1e-6)
        np.testing.assert_allclose(
            sample(length).mean(1), np.roll(centre, 1, axis=0), atol=1e-6
        )
        for d in (-10.0, 0.076, 2.51):
            pts = sample(d)
            self.assertTrue(
                np.allclose(np.linalg.norm(pts[:, 0] - pts[:, 1], axis=1), 0.12)
            )
        with self.assertRaisesRegex(ValueError, "spacing"):
            link_path(shoes * 2)

    def test_origins_and_trail(self):
        zones = emitters()
        self.assertEqual(START, motion.HITS[0] - motion.LEAD[0])
        self.assertFalse(list(clouds(START, zones["origin"])))
        self.assertTrue(list(clouds(START + 1, zones["origin"])))
        self.assertFalse(list(clouds(START + 1, zones["target"])))
        self.assertFalse(list(clouds(167, zones["origin"])))
        self.assertEqual({row[3] for row in clouds(167, zones["target"])}, {3})
        self.assertFalse(list(clouds(224, zones["target"])))

    def test_invalid_cue_or_return(self):
        for clip in ([], [0, 0], [0, float("nan")], [float("inf")]):
            with self.assertRaisesRegex(ValueError, "invalid cue test"):
                sound.cue_start(np.asarray(clip), "test")
        self.assertEqual(sound.cue_start(np.array([0.0, 0.12, -0.25, 1.0]), "test"), 2)
        with patch.object(sound, "FRAMES", max(d for d, _ in sound.RETURNS)):
            with self.assertRaisesRegex(ValueError, "Return outside"):
                sound.mix({}, {}, "40")

    def test_sound(self):
        data, _ = fake()
        register = json.loads(
            (motion.HERE.parents[2] / "data/audio_sources.json").read_bytes()
        )["files"]
        allowed = {
            i["set"]
            for i in register
            if i["status"] == "imported" and i["licence"] == "CC0-1.0"
        }
        pins = json.loads((motion.HERE / "armour_audio.json").read_bytes())
        self.assertEqual(set(pins), set(sound.EXTRA))
        for name, h in pins.items():
            self.assertIn(name.split("/")[0], allowed)
            self.assertRegex(h, "^[a-f0-9]{64}$")
        cue = list(sound.score(data))
        self.assertEqual([i for name, i, _, x in cue if x > 0], [24, 28, 33, 53, 79])
        for item in data["loose"].values():
            self.assertIn(item["land"], [i for _, i, _, _ in cue])
        pulse = np.zeros(sound.FRAMES + sound.RATE)
        pulse[501] = 0.5
        pulse.flags.writeable = False
        cuts = {stem: pulse for stem in (*sound.EXTRA, *STEMS)}
        audio = sound.mix(data, cuts, "40")
        for f in motion.HITS:
            a, b = audio[f * sound.RATE // motion.FPS]
            self.assertGreater(a, b)
        for v in sound.VIEWS:
            pcm = sound.mix(data, cuts, v)
            self.assertEqual(pcm.shape, (336000, 2))
            self.assertLessEqual(abs(pcm).max(), 25000)
            self.assertFalse(pcm[-1].any())
