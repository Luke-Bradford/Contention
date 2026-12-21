"""Tests for film_sheets.py (#1321): film.txt parsing and the sheets' layout (no Pillow, no ffmpeg needed)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import film_sheets as fs  # noqa: E402

FILM = "\n".join([
    "# Contention film (#1321): map greybox_01, scenario slice, seed 1, AI 0,1, 5 fps (every 4 ticks), from 1:00.0 (tick 1200) "
    "to 1:00.8 (tick 1216), camera auto-director",
    "# frame\ttick\ttime\tcamera\tevents since the frame before",
    "0\t1200\t1:00.0\tauto: the fighting (no event yet); focus (300, 400) h45\t-",
    "1\t1204\t1:00.2\tauto: kill at (310, 420) from 1:00.1 (cut); focus (310, 420) h45\tshots 3, hits 1 | kill: sq 7 edp_rifle_squad by "
    "sq 2 adc_rifle_squad (adc_rifle)",
    "2\t1208\t1:00.4\tauto: kill at (310, 420) from 1:00.1 (cut); focus (310, 420) h45\tshots 2",
    "3\t1212\t1:00.6\tauto: kill at (310, 420) from 1:00.1 (cut); focus (310, 420) h45\tbuilding damaged: house_1 (b3) state 2 | "
    "smoke: at (300, 410) by sq 4 adc_rifle_squad | +3 more",
    "4\t1216\t1:00.8\tauto: building damaged at (320, 430) from 1:00.6 (ease); focus (318, 428) h45\trounds fired 6, blasts 1",
    "# end (the end of the film): tick 1216 (1:00.8), hash 0123456789abcdef, 5 frames, 2 camera moves; over the film: shots 5",
    "",
])


class ParseTest(unittest.TestCase):
    def test_header_and_frames(self):
        header, frames = fs.parse_film(FILM)
        self.assertEqual(len(header), 3)
        self.assertEqual([f.index for f in frames], [0, 1, 2, 3, 4])
        self.assertEqual(frames[1].tick, 1204)
        self.assertEqual(frames[1].clock, "1:00.2")
        self.assertTrue(frames[1].camera.startswith("auto: kill"))
        self.assertEqual(fs.film_fps(header), 5)

    def test_bad_line(self):
        with self.assertRaises(ValueError):
            fs.parse_film("0\t1200\t1:00.0\tonly four")

    def test_listed_events(self):
        _, frames = fs.parse_film(FILM)
        self.assertEqual(frames[0].listed(), [])
        self.assertEqual(frames[1].listed(), ["kill: sq 7 edp_rifle_squad by sq 2 adc_rifle_squad (adc_rifle)"])
        self.assertEqual(frames[2].listed(), [])
        self.assertEqual(frames[3].listed(), ["building damaged: house_1 (b3) state 2", "smoke: at (300, 410) by sq 4 adc_rifle_squad"])
        self.assertEqual(fs.more_count(frames[3].events), 3)
        self.assertEqual(frames[4].listed(), [])

    def test_fps_default(self):
        self.assertEqual(fs.film_fps(["no rate here"]), 5)
        self.assertEqual(fs.film_fps(["... 10 fps (every 2 ticks) ..."]), 10)


class LayoutTest(unittest.TestCase):
    def test_pick(self):
        self.assertEqual(fs.pick(5), [0, 1, 2, 3, 4])
        picked = fs.pick(50)
        self.assertEqual(len(picked), 16)
        self.assertEqual(picked[0], 0)
        self.assertEqual(picked[-1], 49)
        self.assertEqual(picked, sorted(set(picked)))

    def test_windows(self):
        frames = [fs.Frame(i, 1200 + 4 * i, "", "", "-") for i in range(120)]  # 24 s at 5 fps
        w = fs.windows(frames, 10)
        self.assertEqual([len(x) for x in w], [50, 50, 20])
        self.assertEqual(w[1][0].tick, 1400)
        self.assertEqual(fs.windows([], 10), [])

    def test_tile_label(self):
        _, frames = fs.parse_film(FILM)
        self.assertEqual(fs.tile_label(frames, 0, 1), "1:00.0")
        # frames 0..2 stand for one tile: the kill, nothing more
        self.assertEqual(fs.tile_label(frames, 0, 3), "1:00.0  kill")
        # frames 3..4: the building, then the smoke and 3 more
        self.assertEqual(fs.tile_label(frames, 3, 5), "1:00.6  building damaged +4")

    def test_sheet_events_and_counts(self):
        _, frames = fs.parse_film(FILM)
        lines = fs.sheet_events(frames)
        self.assertEqual(lines[0], "1:00.2  kill: sq 7 edp_rifle_squad by sq 2 adc_rifle_squad (adc_rifle)")
        self.assertEqual(lines[-1], "+3 more events (see film.txt)")
        self.assertEqual(len(lines), 4)
        self.assertEqual(fs.sheet_counts(frames), "shots 5, hits 1, rounds fired 6, blasts 1")

    def test_sheet_events_cap(self):
        many = [fs.Frame(i, i, "0:00.0", "", "kill: x") for i in range(fs.MAX_EVENT_LINES + 5)]
        lines = fs.sheet_events(many)
        self.assertEqual(len(lines), fs.MAX_EVENT_LINES + 1)
        self.assertEqual(lines[-1], "+5 more events (see film.txt)")

    def test_mp4_command(self):
        cmd = fs.mp4_command("ffmpeg", "D:/f", 5, "D:/f/film.mp4")
        self.assertEqual(cmd[cmd.index("-framerate") + 1], "5")
        self.assertIn(os.path.join("D:/f", "frame_%05d.png"), cmd)
        self.assertEqual(cmd[-1], "D:/f/film.mp4")


class CountedMatchesGameTest(unittest.TestCase):
    """COUNTED must name the game's counted kinds (ContentionFilm.cpp CountedOrder via KindName), in its order."""

    def test_counted_names_match_the_cpp(self):
        import re
        cpp = os.path.join(os.path.dirname(__file__), "..", "..", "Source", "Contention", "Private", "ContentionFilm.cpp")
        with open(cpp, encoding="utf-8") as f:
            text = f.read()
        names = dict(re.findall(r'case EKind::(\w+): return TEXT\("([^"]*)"\);', text))
        order = re.search(r"CountedOrder\[\] = \{([^}]*)\}", text)
        self.assertIsNotNone(order, "CountedOrder not found in ContentionFilm.cpp")
        kinds = re.findall(r"EKind::(\w+)", order.group(1))
        missing = [k for k in kinds if k not in names]
        self.assertEqual(missing, [], "no `case EKind::X: return TEXT(\"...\");` line in KindName for these")
        self.assertEqual(tuple(names[k] for k in kinds), fs.COUNTED)


if __name__ == "__main__":
    unittest.main()
