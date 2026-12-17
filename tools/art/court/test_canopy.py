"""Exercise the selected records and make each missing comparison fail closed."""

from pathlib import Path
from copy import deepcopy
import json
import sys
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canopy_record import RECORD, validate, names, STATES, verify, digest, UNIT, SLOT
from canopy_view import compare, accept, sources


HERE = Path(__file__).resolve().parent


class Canopy(TestCase):
    def test_layout(self):
        with TemporaryDirectory() as tmp:
            court = Path(tmp)
            with self.assertRaisesRegex(ValueError, "under Saved/Court/Organic"):
                sources(court / "wrong")
            root = court / "Organic" / "CanopyCandidate"
            with self.assertRaisesRegex(ValueError, "Missing Motorpool source"):
                sources(root)
            yard = court / "Field/Motorpool/Yard/adc_logistics.blend"
            yard.parent.mkdir(parents=True)
            yard.touch()
            cooling = root.parent / "Cooling"
            for h in (40, 150):
                with self.assertRaisesRegex(ValueError, f"Missing #993 {h} m"):
                    sources(root)
                folder = cooling / f"truck{h}"
                folder.mkdir(parents=True)
                (folder / "pose.json").touch()
            for name in ("Canopy", "CanopyCandidate"):
                self.assertEqual(sources(root.parent / name), (yard, cooling))

    def test_pairs(self):
        original = json.loads((HERE / RECORD).read_bytes())
        self.assertEqual(len(validate(original)), 6)
        for key in names():
            for field, value in (
                ("triangles", True),
                ("vertices", -1),
                ("sha256", "a"),
                ("sidecar", ""),
            ):
                pins = deepcopy(original)
                pins["meshes"][key][field] = value
                with self.assertRaises(ValueError):
                    validate(pins)
        for state in STATES:
            pins = deepcopy(original)
            rows = pins["meshes"]
            rows[state + "_far"]["triangles"] = rows[state]["triangles"]
            with self.assertRaises(ValueError):
                validate(pins)
            del rows[state + "_far"]
            with self.assertRaises(ValueError):
                validate(pins)

    def test_delivery(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            pins = json.loads((HERE / RECORD).read_bytes())
            for key, name in names().items():
                row = pins["meshes"][key]
                mesh = root / (name + ".fbx")
                mesh.write_bytes(key.encode())
                row["sha256"] = digest(mesh)
                meta = mesh.with_suffix(".json")
                meta.write_text(
                    json.dumps(
                        dict(
                            name=name,
                            unit=UNIT,
                            part=key,
                            front="-Y",
                            slots=[SLOT],
                            units="metres",
                            triangles=row["triangles"],
                            sha256=row["sha256"],
                        )
                    ),
                    encoding="utf8",
                )
                row["sidecar"] = digest(meta)
            (root / RECORD).write_text(json.dumps(pins), encoding="utf8")
            with patch("canopy_record.selection", return_value=pins):
                self.assertEqual(verify(root), pins)
                for file in root.iterdir():
                    original = file.read_bytes()
                    file.write_bytes(b"{}")
                    with self.assertRaises(ValueError):
                        verify(root)
                    file.write_bytes(original)
                (root / "stale").write_bytes(b"extra")
                with self.assertRaises(ValueError):
                    verify(root)

    def test_exposed_surface(self):
        mask = np.array([[True, False], [False, True]])
        ref = (mask, np.ones((2, 2)), np.zeros((2, 2, 3), "u1"))
        new = compare(
            ref,
            (mask, np.array([[1.01, 1.0], [1.0, 1.2]]), np.full((2, 2, 3), 255, "u1")),
        )
        self.assertEqual(new["within_10cm"], 0.5)
        self.assertEqual(new["mean_channel_delta"], 255)
        with self.assertRaises(ValueError):
            compare(ref, (np.zeros_like(mask), *ref[1:]))
        with self.assertRaises(ValueError):
            compare(ref, (mask, np.full((2, 2), np.nan), ref[2]))

    def test_actual_views(self):
        data = json.loads((HERE / "canopy_views.json").read_bytes())
        self.assertEqual(data["states"], STATES)
        self.assertEqual(set(data["cameras"]), {"40", "150"})
        for height in (40, 150):
            report = data["cameras"][str(height)]
            accept(report, height)
            for field, value in (
                ("within_10cm", 0.3),
                ("overlap", 0.45),
                ("mean_channel_delta", 42),
                ("imported", 9999),
            ):
                bad = deepcopy(report)
                bad["spent"][field] = value
                with self.assertRaises(ValueError):
                    accept(bad, height)
