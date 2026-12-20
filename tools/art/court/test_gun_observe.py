"""Synthetic trace rows exercise the same guard the Unreal stage uses."""

from hashlib import sha256
import json
from math import cos, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase

from gun_observe import observe, read, verify


class Observations(TestCase):
    def test_art_release(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            image = folder / "Ruts.png"
            record = folder / "ruts.json"
            image.write_bytes(b"test")
            digest = sha256(image.read_bytes()).hexdigest()
            record.write_text(json.dumps(dict(map_sha256="map", sha256=digest, plants=[])))
            release = folder / "gun_release.json"
            release.write_text(json.dumps({"ruts.json": sha256(record.read_bytes()).hexdigest(), "Ruts.png": digest}))
            with patch("gun_observe.__file__", str(folder / "gun_observe.py")):
                self.assertEqual(verify(folder, ("map",)), ([], image, digest))
                with self.assertRaisesRegex(ValueError, "Mismatched"):
                    verify(folder, ("different",))
                for file in (image, record):
                    raw = file.read_bytes()
                    file.write_bytes(raw + b" ")
                    with self.assertRaisesRegex(ValueError, "Unreviewed"):
                        verify(folder, ("map",))
                    file.write_bytes(raw)

    def test_failed_take(self):
        with patch("gun_observe.subprocess.run") as run:
            run.return_value.stdout = ""
            run.return_value.stderr = "seed 4 subject died at tick 3\n"
            with self.assertRaisesRegex(ValueError, "subject died at tick 3"):
                observe(Path(__file__))
            self.assertEqual(run.call_args.kwargs["cwd"], Path(__file__).resolve().parents[3])
            self.assertEqual(run.call_args.kwargs["timeout"], 60)

    def test_matched(self):
        lines = []
        for tick in range(1, 62):
            t = max(0, min((tick - 45) / 2, (58 - tick) / 11))
            lines.append(
                f"4 {tick} 370 789 -90 -3 1 0 0 {int(tick == 45)} {int(tick < 45)} "
                f"-9.45669118221 5.9850885757 0 0.986410076191 0.164302043775 0 {0.36*t*t*(3-2*t)}"
            )
        for tick in range(1, 343):
            age = (tick - 1) / 20
            u = min(1, age / 0.48)
            jam = u * u * (3 - 2 * u)
            a = radians(-6.5 * jam)
            lines.append(
                f"5 {tick} 370 789 -90 -88 0 1 {age} 0 1 0 {-6.5*jam} {jam} {cos(a)} 0 {sin(a)} {0.52*jam}"
            )
        armed, stopped_gun = read("\n".join(lines))
        self.assertEqual([s.tick for s in armed if s.shot], [45])
        self.assertEqual(stopped_gun[-1].stroke, 0.52)
        with self.assertRaises(ValueError):
            read("\n".join(lines[:-1]))
        with self.assertRaisesRegex(ValueError, "Invalid number at observation 1"):
            read(lines[0].replace("4 1 ", "4 1e0 ", 1))
        for i, field, value in ((0, 2, "nan"), (1, 1, "1"), (44, 9, "0"), (46, 17, "0"),
                                (55, 11, "0"), (68, 9, "1"), (78, 6, "1"), (72, 7, "0"), (72, 16, "1")):
            copy = list(lines)
            parts = copy[i].split()
            parts[field] = value
            copy[i] = " ".join(parts)
            with self.subTest(row=i, field=field), self.assertRaises(ValueError):
                read("\n".join(copy))
