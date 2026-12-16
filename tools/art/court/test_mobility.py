"""Source-only checks for the Vale mobility comparison."""

import json
from pathlib import Path
from hashlib import sha256
import sys
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import junction_review
import mobility as m
import mobility_audio as sound
import mobility_review as film
import mobility_flow as flow


class Landing(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh = np.zeros((m.COUNT, 60, 3))
        cls.mesh[:, :, 0] = (-0.16 * (np.arange(m.COUNT) - 54))[:, None]
        cls.mesh[:, :, 1] = -1.5
        cls.mesh[:, :, 2] = 1.2
        cls.mesh[:, ::2, 2] += 0.035
        cls.mesh[:, 1::2, 2] -= 0.035
        cls.paths = m.solve(cls.mesh, cls.grade)

    @staticmethod
    def grade(x, y):
        return x * 0.018 + y * 0.012

    def test_release_matches_intact(self):
        expected = self.mesh[list(m.FALLEN)] + [m.through(m.CONTACT), 0, 0]
        np.testing.assert_allclose(
            m.evaluate(self.mesh, self.paths, m.CONTACT), expected, atol=1e-8
        )
        self.assertEqual(sorted(m.KEPT + m.FALLEN), list(range(m.COUNT)))
        self.assertEqual(len(m.FALLEN), 38)

    def test_fall_and_static_handover(self):
        self.assertTrue(all(m.CONTACT < t < m.SETTLE for t, _ in self.paths))
        for f in range(m.CONTACT, m.SETTLE + 1):
            points = m.evaluate(self.mesh, self.paths, f)
            clearance = points[:, :, 2] - self.grade(points[:, :, 0], points[:, :, 1])
            self.assertGreaterEqual(clearance.min(), -0.0001)
            np.testing.assert_allclose(
                np.linalg.norm(points[:, 0] - points[:, 1], axis=1), 0.07
            )
        self.assertLess(clearance.min(axis=1).max(), 0.006)
        np.testing.assert_array_equal(points, m.evaluate(self.mesh, self.paths, m.LAST))

    def test_invalid_mesh(self):
        with self.assertRaises(ValueError):
            m.solve(self.mesh[:90], self.grade)
        with self.assertRaises(ValueError):
            m.normal(np.zeros((3, 3)))

    def test_pose_stream(self):
        transforms = np.zeros((43, 38, 7))
        transforms[:, :, 3] = 1
        transforms[0, :, 0] = 1
        m.check_samples(transforms)
        with self.assertRaises(ValueError):
            m.check_samples(transforms[:, :37])
        for key, val in [
            ((0, 1, 0), 0),
            ((1, 0, 0), np.nan),
            ((2, 2, 3), 0.9),
            ((-1, 1, 1), 0.01),
        ]:
            bad = transforms.copy()
            bad[key] = val
            with self.assertRaises(ValueError):
                m.check_samples(bad)

    def test_separate_surviving_outcome(self):
        self.assertAlmostEqual(m.through(m.CONTACT), -1.3125)
        self.assertTrue(
            np.all(np.diff(m.through(np.arange(m.CONTACT, m.LAST + 1))) > 0)
        )
        self.assertGreater(m.through(m.LAST), 11)


class MatchedClips(TestCase):
    def test_frames_and_cameras(self):
        self.assertEqual(film.TOTAL, 144)
        self.assertEqual(m.CONTACT - m.FIRST, 34)
        for h in m.VIEWS:
            self.assertEqual(film.screen(m.FOCUS, h), (320, 180))
            for cue in film.trace():
                if cue["departure"] > m.FIRST and cue["contact"] <= m.LAST:
                    for side in ["from_m", "to_m"]:
                        film.window(cue[side], h, 16 if h == 40 else 6)
        with self.assertRaises(ValueError):
            film.window([1000, 1400, 0], 40, 10)

    def test_audio_continuity(self):
        a = np.zeros((sound.LENGTH, 2), dtype=np.int16)
        b = a.copy()
        with self.assertRaises(ValueError):
            sound.check_pair(a, b)
        b[-4000] = 15
        sound.check_pair(a, b)
        b[0] = 1
        with self.assertRaises(ValueError):
            sound.check_pair(a, b)

    def test_different_media_required(self):
        pins = {name: str(i) for i, name in enumerate(sorted(film.FILES))}
        page = film.page(pins)
        self.assertIn(b"const mobilityMedia=", page)
        self.assertEqual(page.count(b'href="index.html"'), 2)
        with self.assertRaises(ValueError):
            film.page(dict(pins, **{"hold40.mp4": pins["roll40.mp4"]}))
        del pins["hold40.mp4"]
        with self.assertRaises(ValueError):
            film.page(pins)

    def test_flow_hangs_in_world_space(self):
        original = np.array([0.43, -1.6, 1.4])
        velocity = np.zeros(3)
        events = [
            (time, original, velocity, 1, 2, 1, kind, 1)
            for kind, time in [(0, 55), (0, 83), (2, 86), (3, 150)]
        ]
        air = SimpleNamespace(emitters=lambda: {"target": events}, travel=lambda _: 0)
        a, b = (list(flow.records(air, take, [96, 97])) for take in m.TAKES)
        self.assertEqual(len(a) - len(b), 24)
        self.assertEqual(b[0][3], 1)
        self.assertGreater(b[1][2][2], 0)
        self.assertLess(b[2][5], 1)
        for i in range(3):
            np.testing.assert_equal(a[i][1], b[i][1])
        self.assertAlmostEqual(b[3][1][0] - a[3][1][0], m.through(150))
        self.assertTrue(all(96 <= e[0] < 100 and e[6] == 2 for e in a[4:]))
        np.testing.assert_equal(original, [0.43, -1.6, 1.4])

    def test_gallery_root(self):
        with TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            saved = repo / "Saved"
            site = saved / "Art"
            site.mkdir(parents=True)
            root = saved / "Court/Organic/Mobility"
            root.mkdir(parents=True)
            (root.parent / "Junction").mkdir()
            for name in ("index.html", "latest.js"):
                (site / name).touch()
            for code in (repo, saved / "Court/916-mobility"):
                with patch.object(junction_review, "HERE", code / "tools/art/court"):
                    self.assertEqual(film.gallery(root), site)
                    for bad in (
                        saved / "Court/Other/Mobility",
                        root.parent / "Junction",
                        repo / "Other/Court/Organic/Mobility",
                    ):
                        with self.assertRaises(ValueError):
                            film.gallery(bad)
            (site / "latest.js").unlink()
            with patch.object(junction_review, "HERE", repo / "tools/art/court"):
                with self.assertRaisesRegex(ValueError, "Missing main gallery"):
                    film.gallery(root)

    def encoded(self, root):
        working = root / "encoded"
        working.mkdir()
        pins = {}
        for name in film.FILES:
            (working / name).write_bytes(name.encode())
            pins[name] = m.digest(working / name)
        return pins

    def test_review_independent_of_working_encodes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            working = root / "encoded"
            pins = self.encoded(root)
            clip = "hold40.mp4"
            (working / clip).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, clip):
                film.snapshot(root, pins)
            self.assertFalse((root / "review").exists())
            (working / clip).write_bytes(clip.encode())
            release = film.snapshot(root, pins)
            (working / clip).write_bytes(b"new work")
            self.assertEqual(film.snapshot(root, pins), release)
            self.assertEqual((release / clip).read_bytes(), clip.encode())
            (release / clip).write_bytes(b"external edit")
            with self.assertRaisesRegex(ValueError, clip):
                film.snapshot(root, pins)
            self.assertEqual((release / clip).read_bytes(), b"external edit")

    def test_concurrent_publish(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            pins = self.encoded(root)
            rename = Path.rename
            dest = root / "review"

            def competing_rename(stage, target):
                self.assertEqual(target, dest)
                target.mkdir()
                for name in film.FILES:
                    (target / name).write_bytes((stage / name).read_bytes())
                return rename(stage, target)

            with patch.object(Path, "rename", side_effect=PermissionError("denied")):
                with self.assertRaisesRegex(OSError, "Could not install the release"):
                    film.snapshot(root, pins)
            with patch.object(
                Path, "rename", autospec=True, side_effect=competing_rename
            ):
                self.assertEqual(film.snapshot(root, pins), dest)
            film.check_snapshot(dest, pins)

    def test_snapshot_resolves_private_root(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "assets"
            source.mkdir()
            pins = self.encoded(source)
            link = root / "private"
            if sys.platform == "win32":
                from _winapi import CreateJunction

                CreateJunction(str(source), str(link))
            else:
                link.symlink_to(source, target_is_directory=True)
            self.assertEqual(film.snapshot(link, pins), source / "review")

    def test_mix_reports_missing_contact(self):
        events = film.trace()
        launch, impact = sound.positions(events)
        self.assertEqual(len(launch), len(events))
        self.assertEqual(len(impact), len(events))
        for frame in [m.CONTACT, sound.HOUSE[-1], sound.CAB[0], sound.CAB[-1]]:
            with self.assertRaisesRegex(
                ValueError, f"Missing contact at frame {frame}"
            ):
                sound.positions([row for row in events if row["contact"] != frame])

    def test_light_and_camera(self):
        reference = np.zeros((4, 4), dtype="f")
        film.light_check(reference, reference + 10, reference + 1)
        with self.assertRaises(ValueError):
            film.light_check(reference, reference + 1, reference)
        with self.assertRaises(ValueError):
            film.light_check(reference, reference + 10, reference + 20)
        for h in m.VIEWS:
            home, ahead = film.outcome_windows(h)
            marked = np.zeros((360, 640))
            marked[home] = 1
            self.assertEqual(marked[ahead].sum(), 0)

    def test_published_page(self):
        record = json.loads((m.HERE / "mobility_review.json").read_bytes())
        lighting = {
            f"guard{take}{h}/{sky}-{f:04}.png"
            for take in m.TAKES
            for h in m.VIEWS
            for sky in ("sun", "cloud")
            for f in (m.CONTACT + 12, m.LAST)
        }
        self.assertEqual(set(record["lighting"]), lighting)
        self.assertEqual(len(set(record["lighting"].values())), 16)
        for key in ("lighting", "media"):
            for digest in record[key].values():
                self.assertRegex(digest, "^[a-f0-9]{64}$")
        page = film.page(record["media"])
        self.assertEqual(sha256(page).hexdigest(), record["html"])
        self.assertNotIn(b"__MEDIA__", page)
        self.assertNotIn(b"guardhold", page)

    def test_pinned_release(self):
        record = json.loads((m.HERE / "mobility_kit.json").read_bytes())
        self.assertTrue(record["presentation_only"])
        self.assertEqual(record["source"], m.SOURCE)
        self.assertEqual(record["contact_frames"], [96, 97])
        notes = (m.HERE / "MOBILITY.md").read_text(encoding="utf8")
        rows = [
            [c.strip() for c in line.strip().strip("|").split("|")]
            for line in notes.splitlines()
            if line.lstrip().startswith("|")
        ]
        (header,) = [
            row for row in rows if "Detail" in row and "Triangles for this side" in row
        ]
        for height, suffix in [(40, ""), (150, "_far")]:
            pieces = [record["pieces"][k + suffix] for k in ("strip", "anchor")]
            total = sum(x["triangles"] for x in pieces)
            (row,) = [
                row
                for row in rows
                if f"{height} m" in row and row[header.index("Detail")] == f"{height} m"
            ]
            cell = row[header.index("Triangles for this side")]
            self.assertEqual(int("".join(cell.split()).replace(",", "")), total)
            self.assertEqual(sum(x["links"] for x in pieces), m.COUNT)
