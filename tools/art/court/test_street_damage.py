"""Source-only checks for #916. Run street_finish in Blender for geometry checks."""

import json
import unittest
from unittest.mock import patch

import numpy as np

import street_audio as audio
from street_timing import BEATS, FRAMES, FPS, HOLD, plate
from street_verify import HERE, NEAR


class Street(unittest.TestCase):
    def test_budget(self):
        data = json.loads((HERE / "street_release.json").read_bytes())
        entries = data["assets"]
        self.assertEqual(set(entries), NEAR | {key + "_Far" for key in NEAR})
        self.assertEqual(len({m["sha256"] for m in entries.values()}), len(entries))
        for name in NEAR:
            far = entries[name + "_Far"]["triangles"]
            self.assertGreater(far, 0)
            self.assertLess(far, 0.36 * entries[name]["triangles"])
        total = [
            sum(entries[k + suffix]["triangles"] for k in NEAR if "OpenBay" not in k)
            for suffix in ("", "_Far")
        ]
        self.assertEqual(total, [67317, 17941])

    def test_no_frozen_action(self):
        self.assertEqual(FRAMES / FPS, 8)
        self.assertEqual(list(BEATS.values()), [24, 52, 84, 96])
        self.assertTrue(all(plate(i) == 0 for i in range(BEATS["road"])))
        self.assertTrue(all(plate(i) == i for i in range(BEATS["road"], HOLD)))
        self.assertTrue(all(plate(i) == 191 for i in range(HOLD, FRAMES)))
        for i in (-1, FRAMES):
            with self.assertRaises(ValueError):
                plate(i)

    def test_motion_footprint(self):
        meta = json.loads((HERE / "street_motion.json").read_bytes())
        self.assertEqual([m["cue"] for m in meta["meshes"]], list(BEATS))
        self.assertEqual(meta["fps"], FPS)
        self.assertLess(meta["max_error_m"], 0.01)
        self.assertEqual(meta["format"], "RGBA16F")
        width, height = meta["size"]
        self.assertLessEqual(width * height * 8, 4 * 1024**2)
        self.assertLessEqual(meta["samples"] * meta["rows_per_sample"], height)
        corners = sum(8 * m["chips"] for m in meta["meshes"])
        self.assertLessEqual(corners, width * meta["rows_per_sample"])
        self.assertEqual(corners, 595 * 8)
        for m in meta["meshes"]:
            self.assertEqual(m["chips"] * 12, m["triangles"])
            self.assertEqual(m["slots"], ["ValeFracture"])
            lo, hi = m["motion_bounds"]
            self.assertTrue(np.all(np.array(lo) <= m["bounds"][0]))
            self.assertTrue(np.all(np.array(hi) >= m["bounds"][1]))

    def test_tracks(self):
        files = json.loads((HERE / "street_audio.json").read_bytes())
        self.assertEqual(files.keys(), {item[0] for item in audio.TRACKS})
        sources = json.loads((HERE.parents[2] / "data/audio_sources.json").read_bytes())
        sets = {
            i["set"]
            for i in sources["files"]
            if i["status"] == "imported" and i["licence"] in {"CC0-1.0", "own"}
        }
        for path, digest in files.items():
            self.assertIn(path.split("/")[0], sets)
            self.assertRegex(digest, "^[0-9a-f]{64}$")
        self.assertEqual({item[1] for item in audio.TRACKS}, {None, *BEATS})

    def test_sync(self):
        def clicks(path):
            out = np.zeros(audio.RATE * 3)
            timing = next(
                item[2]
                for item in audio.TRACKS
                if path.as_posix().endswith(item[0] + ".wav")
            )
            out[round(abs(timing) * audio.RATE) + 144] = 0.5
            return out

        with (
            patch.object(audio, "read_track", side_effect=clicks),
            patch.object(audio.Path, "read_bytes", return_value=b"sound"),
        ):
            pcm, _ = audio.mix(HERE)
        self.assertEqual(pcm.shape, (audio.RATE * 8, 2))
        for f in BEATS.values():
            start = round(audio.RATE * f / FPS)
            self.assertGreater(
                np.abs(pcm[start : start + audio.RATE // FPS]).max(), 1000
            )
        self.assertLessEqual(np.abs(pcm).max(), 26000)
        self.assertFalse(pcm[-1].any())
