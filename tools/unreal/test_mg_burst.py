"""Tests for mg_burst.py (#1075).

  python -m unittest discover -s tools/unreal -v
"""
import copy
import json
import os
import unittest

import mg_burst

PACK = os.environ.get("CONTENTION_BURST", "D:/Repos/Contention/Saved/Court/Burst904")
RELEASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "court", "mg_release.json")
SHA = "a" * 64


def burst(atlas=b"atlas"):
    clips = []
    for t in range(5):
        clips.append({"take": t, "view": "side", "start": 12 * t, "count": 6, "pivot_uv": [0.5, 0.9609375]})
        clips.append({"take": t, "view": "front", "start": 12 * t + 6, "count": 6, "pivot_uv": [0.5, 0.5]})
    streaks = {"core": {"cell": 60, "pivot_uv": [0.5, 0.9609375]}, "halo": {"cell": 61, "pivot_uv": [0.5, 0.9609375]},
               "afterglow": {"cell": 62, "pivot_uv": [0.5, 0.9609375]}, "end_on": {"cell": 63, "pivot_uv": [0.5, 0.5]}}
    return dict(mg_burst.ATLAS, clips=clips, streaks=streaks, sha256=mg_burst.sha256(atlas))


def cuts():
    return {"files": {f"{layer}/single/mg_{layer}_{k}.wav": {"sha256": SHA} for layer in mg_burst.LAYERS for k in range(3)}}


class NamesTest(unittest.TestCase):
    def test_names_match_the_cpp_paths(self):
        # ContentionVfx::MgBurstMaterialPath and ContentionAudio::BurstMetaSoundName (checked by the C++ tests too)
        self.assertEqual(mg_burst.material_path(), "/Game/Fx/M_FxMgBurst")
        self.assertEqual(mg_burst.texture_path(), "/Game/Fx/Textures/T_FxMgBurst")
        self.assertEqual(mg_burst.burst_dir(), "/Game/Audio/shot_mg/burst")
        self.assertEqual(mg_burst.metasound_name(2), "MS_shot_mg_burst_2")

    def test_custom_data_is_five_floats_pick_last(self):
        self.assertEqual(len(mg_burst.CUSTOM_DATA), 5)
        self.assertEqual(mg_burst.CUSTOM_DATA[4], "Pick")
        for name in mg_burst.CUSTOM_DATA:
            self.assertIn(name, mg_burst.SAMPLE_HLSL)


class AtlasTest(unittest.TestCase):
    def test_the_assumed_layout_passes(self):
        mg_burst.check_atlas(burst(), b"atlas")

    def test_a_changed_atlas_stops(self):
        with self.assertRaises(ValueError):
            mg_burst.check_atlas(burst(), b"other")

    def test_a_moved_clip_stops(self):
        b = burst()
        b["clips"][3]["start"] = 19
        with self.assertRaises(ValueError):
            mg_burst.check_atlas(b, b"atlas")

    def test_a_missing_clip_stops(self):
        b = burst()
        del b["clips"][-1]
        with self.assertRaises(ValueError):
            mg_burst.check_atlas(b, b"atlas")

    def test_a_moved_streak_stops(self):
        b = burst()
        b["streaks"]["halo"]["cell"] = 62
        with self.assertRaises(ValueError):
            mg_burst.check_atlas(b, b"atlas")

    def test_another_timing_stops(self):
        b = burst()
        b["frame_s"] = 0.02
        with self.assertRaises(ValueError):
            mg_burst.check_atlas(b, b"atlas")


class ReleaseTest(unittest.TestCase):
    def test_release_hashes_are_checked(self):
        files = {"burst.json": json.dumps(burst()).encode(), "shot_mg/cuts.json": json.dumps(cuts()).encode()}
        release = {"sha256": {k: mg_burst.sha256(v) for k, v in files.items()}}
        b, c = mg_burst.check_release(release, files.__getitem__)
        self.assertEqual(b["grid"], [8, 8])
        self.assertEqual(len(c["files"]), 12)
        files["shot_mg/cuts.json"] = b"{}"
        with self.assertRaises(ValueError):
            mg_burst.check_release(release, files.__getitem__)

    def test_a_release_without_a_hash_stops(self):
        with self.assertRaises(ValueError):
            mg_burst.check_release({"sha256": {"burst.json": SHA}}, lambda rel: b"")


class WavPlanTest(unittest.TestCase):
    def test_twelve_edits_into_the_burst_folder(self):
        plan = mg_burst.wav_plan(cuts())
        self.assertEqual(len(plan), 12)
        rel, sha, layer, take, folder, name = plan[0]
        self.assertEqual((rel, layer, take), ("close/single/mg_close_0.wav", "close", 0))
        self.assertEqual((folder, name), ("/Game/Audio/shot_mg/burst/close", "mg_close_0"))
        layers = mg_burst.metasound_layers(plan)
        self.assertEqual(sorted(layers), [0, 1, 2])
        self.assertEqual(list(layers[1]), list(mg_burst.LAYERS))
        self.assertEqual(layers[1]["distant"], "/Game/Audio/shot_mg/burst/distant/mg_distant_1")

    def test_a_missing_edit_stops(self):
        c = cuts()
        del c["files"]["far/single/mg_far_2.wav"]
        with self.assertRaises(ValueError):
            mg_burst.wav_plan(c)

    def test_a_strange_name_stops(self):
        for bad in ("far/single/mg_mid_0.wav", "../far/single/mg_far_0.wav", "far/volley/mg_far_0.wav", "far/single/mg_far_3.wav",
                    "far/single/mg_far_0.wav\n"):
            c = copy.deepcopy(cuts())
            c["files"][bad] = {"sha256": SHA}
            with self.assertRaises(ValueError, msg=bad):
                mg_burst.wav_plan(c)

    def test_a_bad_hash_stops(self):
        for bad in ("nope", SHA + "\n", None):
            c = cuts()
            c["files"]["mid/single/mg_mid_1.wav"] = {"sha256": bad}
            with self.assertRaises(ValueError, msg=repr(bad)):
                mg_burst.wav_plan(c)


@unittest.skipUnless(os.path.isfile(os.path.join(PACK, "burst.json")), "Codex's pack is not on this machine")
class DeliveryTest(unittest.TestCase):
    """The real pack on the server matches the release record and the layout the binding assumes."""

    def test_the_pack(self):
        with open(RELEASE, encoding="utf-8") as f:
            release = json.load(f)

        def read(rel):
            with open(os.path.join(PACK, rel), "rb") as f:
                return f.read()
        b, c = mg_burst.check_release(release, read)
        mg_burst.check_atlas(b, read(b["texture"]))
        for rel, sha, *_ in mg_burst.wav_plan(c):
            self.assertEqual(mg_burst.sha256(read(f"shot_mg/{rel}")), sha, rel)


if __name__ == "__main__":
    unittest.main()
