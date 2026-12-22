"""Tests for film_read.py (#1344): the log line format ContentionBattleView writes and the sums over it."""

import unittest

import film_read


def line(frame, flash=(0, 0.0), smoke=(0, 0.0), impact=(0, 0.0), tracer=(0, 0.0, 0.0), spawned=(0, 0, 0)):
    return (
        f"[2026.12.21-10.00.00:000][  1]LogContention: Display: Film read: frame {frame}: flash {flash[0]} {flash[1]:.1f} px; "
        f"smoke {smoke[0]} {smoke[1]:.1f} px; impact {impact[0]} {impact[1]:.1f} px; tracer {tracer[0]} {tracer[1]:.1f} x "
        f"{tracer[2]:.1f} px; spawned flashes {spawned[0]}, impacts {spawned[1]}, tracers {spawned[2]}"
    )


class FilmReadTest(unittest.TestCase):
    def test_parses_the_game_line(self):
        frames = film_read.parse([line(0, flash=(2, 7.5), tracer=(1, 40.0, 3.0), spawned=(10, 4, 2)), "LogContention: unrelated"])
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0]["flash"], (2, 7.5))
        self.assertEqual(frames[0]["tracer"], (1, 40.0))
        self.assertEqual(frames[0]["tracer_width"], 3.0)
        self.assertEqual(frames[0]["spawned"]["impact"], 4)

    def test_sums(self):
        lines = [
            line(0, flash=(1, 3.0), spawned=(0, 0, 0)),
            line(1, flash=(2, 9.0), impact=(1, 12.0), spawned=(2, 1, 0)),
            line(2, spawned=(4, 1, 0)),
            line(3, flash=(1, 5.0), spawned=(4, 1, 0)),
        ]
        s = film_read.summarise(film_read.parse(lines), min_px=4.0)
        self.assertAlmostEqual(s["flash"]["shown"], 0.75)
        self.assertAlmostEqual(s["flash"]["shown_big"], 0.5)  # 9 and 5 px, not 3
        self.assertEqual(s["flash"]["median_px"], 5.0)
        self.assertEqual(s["flash"]["spawned"], 4)
        self.assertAlmostEqual(s["flash"]["frames_each"], 1.0)  # 4 effect-frames over 4 spawned
        self.assertAlmostEqual(s["impact"]["shown"], 0.25)
        self.assertEqual(s["tracer"]["spawned"], 0)
        self.assertEqual(s["tracer"]["frames_each"], 0.0)

    def test_last_line_of_a_frame_wins(self):
        frames = film_read.parse([line(0, flash=(1, 3.0)), line(0, flash=(5, 8.0))])
        self.assertEqual(frames[0]["flash"], (5, 8.0))

    def test_blast_layers(self):
        def blast(frame, flash, ring):
            return line(frame) + f"; blast flash {flash}; blast dirt 0 0 x 0 px; blast ring {ring}"

        frames = film_read.parse([line(0), blast(1, "2 90 x 80 px", "0 0 x 0 px"), blast(2, "1 40 x 30 px", "72 300 x 120 px"),
                                  blast(3, "0 0 x 0 px", "70 400 x 160 px")])
        layers = film_read.blast_layers(frames)
        self.assertEqual(layers["flash"], {"first": 1, "last": 2, "peak": 1, "size": (90, 80)})
        self.assertEqual(layers["ring"], {"first": 2, "last": 3, "peak": 3, "size": (400, 160)})
        self.assertNotIn("dirt", layers)  # never shown
        self.assertNotIn("smoke", layers)  # not in the line


if __name__ == "__main__":
    unittest.main()
