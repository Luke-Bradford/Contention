"""Tests for demo_video_plan.py and demo_video_edit.py (#893): python -m unittest discover -s tools/unreal -p "test_demo_video*.py"."""
import copy
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_video_edit as edit  # noqa: E402
import demo_video_plan as plan  # noqa: E402

SHOT_LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_video", "shots.json")


def good_shot(**over):
    shot = {
        "id": "s1", "caption": "A caption", "start": 10, "length": 6,
        "camera": [{"t": 0, "x": 100, "y": 200, "height": 60, "yaw": -90}, {"t": 6, "x": 150, "y": 260, "height": 40}],
    }
    shot.update(over)
    return shot


def good_spec(*shots):
    return {"fps": 30, "width": 1920, "height": 1080, "max_seconds": 135,
            "end_card": {"title": "Contention", "lines": ["map 01"], "seconds": 4}, "shots": list(shots) or [good_shot()]}


class TestValidate(unittest.TestCase):
    def test_good_spec_passes(self):
        plan.validate(good_spec())

    def test_the_real_shot_list_passes_and_fits_the_brief(self):
        spec = plan.load(SHOT_LIST)
        self.assertLessEqual(plan.video_seconds(spec), 135)
        self.assertEqual(len({s["id"] for s in spec["shots"]}), len(spec["shots"]))

    def test_bad_values_are_refused(self):
        cases = {
            "id": good_shot(id="has space"), "id empty": good_shot(id=""), "id newline": good_shot(id="a\n"),
            "start before the lead": good_shot(start=1), "length zero": good_shot(length=0), "nan": good_shot(length=float("nan")),
            "bool as number": good_shot(start=True), "sky": good_shot(sky="night"), "ai": good_shot(ai="all"),
            "slowmo": good_shot(slowmo=5), "seed negative": good_shot(seed=-1), "seed float": good_shot(seed=1.5),
            "map path": good_shot(map="../x"), "caption non-ascii": good_shot(caption="caf\u00e9"), "fade": good_shot(fade=9),
            "caption too long once the slow-motion label is added": good_shot(caption="x" * 60, slowmo=2),
            "unknown key": good_shot(colour="red"), "fog": good_shot(fog="no"),
        }
        for name, shot in cases.items():
            with self.subTest(name), self.assertRaises(plan.PlanError):
                plan.validate(good_spec(shot))

    def test_stage_entries_are_checked(self):
        for entry in ("5=Shot", "5=Contention.Order spawn a; 6=Contention.Move 1 2", '5=Contention.Order "x"', "x=Contention.Select 0",
                      "99=Contention.Select 0", "5=Contention.Order spawn a\n"):
            with self.subTest(entry), self.assertRaises(plan.PlanError):
                plan.validate(good_spec(good_shot(stage=[entry])))
        plan.validate(good_spec(good_shot(stage=["5=Contention.Order spawn adc_rifle_squad 0 487 -452.5", "7.5=Contention.Select 3"])))

    def test_camera_is_checked(self):
        base = good_shot()
        bad = {
            "empty": [], "first not at 0": [{"t": 1, "x": 0, "y": 0, "height": 5}],
            "backwards": [{"t": 0, "x": 0, "y": 0, "height": 5}, {"t": 3, "x": 0, "y": 0, "height": 5}, {"t": 2, "x": 0, "y": 0, "height": 5}],
            "past the end": [{"t": 0, "x": 0, "y": 0, "height": 5}, {"t": 7, "x": 0, "y": 0, "height": 5}],
            "height zero": [{"t": 0, "x": 0, "y": 0, "height": 0}], "pitch up": [{"t": 0, "x": 0, "y": 0, "height": 5, "pitch": 10}],
            "far off": [{"t": 0, "x": 1e6, "y": 0, "height": 5}], "track bad": [{"t": 0, "x": 0, "y": 0, "height": 5, "track": -1}],
            "key typo": [{"t": 0, "x": 0, "y": 0, "height": 5, "yaww": 1}],
        }
        for name, cam in bad.items():
            with self.subTest(name), self.assertRaises(plan.PlanError):
                plan.validate(good_spec(dict(base, camera=cam)))

    def test_duplicate_ids_and_overlong_video_are_refused(self):
        with self.assertRaises(plan.PlanError):
            plan.validate(good_spec(good_shot(), good_shot()))
        with self.assertRaises(plan.PlanError):
            plan.validate(good_spec(*[good_shot(id=f"s{i}", length=20) for i in range(8)]))

    def test_frame_budget_counts_slow_motion(self):
        plan.validate(good_spec(good_shot(length=10, slowmo=2)))     # 600 frames
        with self.assertRaises(plan.PlanError):
            plan.validate(good_spec(good_shot(length=20, slowmo=4)))  # 2400 frames


class TestPlan(unittest.TestCase):
    def test_schedule_orders_light_stage_and_camera(self):
        shot = good_shot(sky="lowsun", stage=["4=Contention.Order spawn adc_rifle_squad 0 10 20"])
        self.assertEqual(plan.schedule(shot), [
            "0.5=showhud",
            "1.0=Contention.LightRig lowsun",
            "4=Contention.Order spawn adc_rifle_squad 0 10 20",
            "9=Contention.CameraTo 0 100 200 60 -90",    # the lead: one second before the first frame
            "10=Contention.CameraTo 6 150 260 40",       # the move starts at the first frame and lasts to the next key
        ])

    def test_each_key_moves_from_the_one_before(self):
        keys = [{"t": 0, "x": 1, "y": 2, "height": 30}, {"t": 2, "x": 3, "y": 4, "height": 30}, {"t": 5, "x": 5, "y": 6, "height": 20, "pitch": -40}]
        out = plan.schedule(good_shot(start=20, camera=keys))
        self.assertEqual(out[1], "19=Contention.CameraTo 0 1 2 30")
        self.assertEqual(out[2], "20=Contention.CameraTo 2 3 4 30")
        # A pitch needs a yaw before it on the command: the one the camera has (none was ever given: -90, the default look north).
        self.assertEqual(out[3], "22=Contention.CameraTo 3 5 6 20 -90 -40")
        self.assertNotIn("0.5=showhud", plan.schedule(good_shot(hud=True)))

    def test_track_and_pitch_bands(self):
        keys = [{"t": 0, "x": 0, "y": -12, "height": 40, "yaw": 0, "pitch": "bands", "track": 7}, {"t": 4, "x": 5, "y": -12, "height": 40, "track": "off"}]
        out = plan.schedule(good_shot(start=8, camera=keys))
        self.assertEqual(out[1:], ["7=Contention.CameraTrack 7", "7=Contention.CameraTo 0 0 -12 40 0 bands",
                               "8=Contention.CameraTrack off", "8=Contention.CameraTo 4 5 -12 40"])

    def test_every_schedule_entry_parses_as_the_game_reads_it(self):
        spec = plan.load(SHOT_LIST)
        for shot in spec["shots"]:
            for entry in plan.schedule(shot):
                self.assertRegex(entry, r"^\d+(\.\d+)?=(Contention\.[A-Za-z]+( [A-Za-z0-9_.\-]+)*|showhud)$", shot["id"])
                self.assertNotIn(";", entry)

    def test_game_args(self):
        shot = good_shot(slowmo=2, hud=True, ai="both", seed=7)
        args = plan.game_args(shot, 30, "D:/x/frames/s1")
        self.assertIn("-FPS=60", args)
        self.assertIn("-UseFixedTimeStep", args)
        self.assertIn("-ContentionSeed=7", args)
        self.assertIn("-ContentionAI=0,1", args)
        self.assertIn("-ContentionNoFog", args)
        self.assertIn("-ContentionCaptureUI", args)
        self.assertIn("-ContentionCapture=D:/x/frames/s1", args)
        self.assertIn("-ContentionCaptureFrom=10", args)
        plain = plan.game_args(good_shot(), 30, "D:/x/f")
        self.assertNotIn("-ContentionCaptureUI", plain)
        self.assertNotIn("-ContentionAI=0,1", plain)
        self.assertIn("-FPS=30", plain)
        self.assertIn("-ContentionNoAI", plan.game_args(good_shot(ai="none"), 30, "D:/x/f"))
        with self.assertRaises(plan.PlanError):
            plan.game_args(good_shot(), 30, "D:/with space/f")

    def test_frame_counts_and_caption_label(self):
        shot = good_shot(length=5, slowmo=4)
        self.assertEqual(plan.frame_count(shot, 30), 600)
        self.assertEqual(plan.frame_count(good_shot(length=5), 30), 150)
        self.assertEqual(plan.video_seconds(good_spec(shot)), 5 * 4 + 4)
        self.assertIn("slow motion 4x, captured at 120 fps", plan.caption(shot, 30))
        self.assertNotIn("slow motion", plan.caption(good_shot(), 30))
        self.assertEqual(plan.run_seconds(good_shot()), 17)


class TestEdit(unittest.TestCase):
    def test_clip_filter_fades_and_no_caption_expansion(self):
        chain = edit.clip_filter(1920, 1080, 6.0, 0.35, "cap.txt")
        self.assertIn("expansion=none", chain)
        self.assertIn("textfile=cap.txt", chain)
        self.assertIn("fade=t=out:st=5.650:d=0.35", chain)
        self.assertIn("fontfile=font.ttf", chain)
        self.assertNotIn("fade", edit.clip_filter(1920, 1080, 6.0, 0, "cap.txt"))

    def test_clip_command_takes_exactly_the_shots_frames(self):
        cmd = edit.clip_command("ffmpeg", "D:\\w\\frames\\s1", 180, 30, "scale=1:1", "out.mp4")
        self.assertEqual(cmd[cmd.index("-frames:v") + 1], "180")
        self.assertEqual(cmd[cmd.index("-i") + 1], "D:/w/frames/s1/frame_%05d.png")
        self.assertEqual(cmd[cmd.index("-t") + 1], "6.000")
        self.assertIn("-an", cmd)

    def test_frame_files_refuses_a_gap(self):
        with tempfile.TemporaryDirectory() as d:
            for i in (0, 1, 3):
                open(os.path.join(d, f"frame_{i:05d}.png"), "wb").close()
            with self.assertRaises(plan.PlanError):
                edit.frame_files(d)
            open(os.path.join(d, "frame_00002.png"), "wb").close()
            os.remove(os.path.join(d, "frame_00003.png"))
            self.assertEqual(edit.frame_files(d), [f"frame_{i:05d}.png" for i in range(3)])

    def test_concat_and_missing_ffmpeg(self):
        self.assertIn("-c", edit.concat_command("ffmpeg", "list.txt", "o.mp4"))
        with self.assertRaises(plan.PlanError):
            edit.find_ffmpeg("D:/does/not/exist/ffmpeg.exe")

    def test_spec_json_round_trips(self):
        spec = good_spec()
        self.assertEqual(plan.validate(json.loads(json.dumps(copy.deepcopy(spec)))), spec)


if __name__ == "__main__":
    unittest.main()
