"""Cold truck regressions that run without the private art or Blender."""

import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import cinder_shape as shape


class ColdTruck(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(shape.RECORD.read_bytes())

    def test_both_levels_and_camera_coverage(self):
        shape.validate(self.record)
        for h in ("40", "150"):
            for key, bad in (
                ("door_rays_clear", 25),
                ("old_door_rays_clear", 24),
                ("triangles", 40000),
                ("gaps_m", [0] * 4 + [float("nan")]),
                ("gaps_m", [0] * 4 + [-0.11]),
                ("views", {}),
            ):
                with self.subTest(camera=h, key=key), self.assertRaises(ValueError):
                    copy = json.loads(shape.RECORD.read_bytes())
                    copy["levels"][h][key] = bad
                    shape.validate(copy)
            self.record["levels"][h]["views"]["0"]["iou"] = 0.91
            with self.assertRaises(ValueError):
                shape.validate(self.record)
            self.record = json.loads(shape.RECORD.read_bytes())

    def test_deformation_keeps_contact_and_lowers_near_front(self):
        v = np.array([[-1, -2.8, 0], [-1, -2.8, 1], [1, -2.8, 1], [-1, 3, 1.0]])
        moved = shape.settle(v)
        np.testing.assert_allclose(v[0], moved[0])
        self.assertTrue(0 < moved[1, 2] < moved[2, 2] < moved[3, 2] < 1)
        with self.assertRaises(ValueError):
            shape.settle(v - 1)

    def test_roof_splits_keep_area_orientation_and_colour(self):
        v = np.array([[0, -2, 3], [1, -2, 3], [0, -1, 3]], float)
        tris = np.array([[0, 1, 2], [2, 1, 0], [0, 0, 1]])
        p, t, col = shape.stipple((v, tris, None), 0.31)
        a, b, c = p[t].transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        self.assertTrue(np.all(normals[:, 2] > 0))
        self.assertAlmostEqual(1, normals[:, 2].sum())
        self.assertTrue(np.all(p[:, 2] == 3) and np.ptp(col) > 0.04)
        with self.assertRaises(ValueError):
            shape.stipple((v, tris, None), 0)

    def test_package_integrity_and_matching_origins(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve()
            kit = root / "Kit"
            kit.mkdir()

            def write(path, info):
                path.write_text(json.dumps(info), encoding="utf8")
                return shape.digest(path)

            pins = root / shape.MANIFEST

            def refresh():
                write(pins, self.record)
                write(kit / shape.MANIFEST, self.record)

            for h, rec in self.record["levels"].items():
                mesh = kit / (rec["name"] + ".fbx")
                mesh.write_bytes(h.encode())
                rec["sha256"] = shape.digest(mesh)
                info = dict(
                    name=rec["name"],
                    sha256=rec["sha256"],
                    triangles=rec["triangles"],
                    unit=shape.UNIT,
                    front="-Y",
                    units="metres",
                    state="burnt",
                    slots=[shape.SLOT],
                    bounds=[[-1, -4, 0], [1, 4, 3]],
                    attach_m=dict(
                        fire=[0, -1, 2],
                        smoke=[0, 1, 2],
                        hatches=[[0, 0, 2], [1, 1, 2], [0, 0, 1]],
                    ),
                )
                data = mesh.with_suffix(".json")
                rec["sidecar"] = write(data, info)
            refresh()
            with patch.object(shape, "RECORD", pins):
                shape.verify(kit)
                for height, row in self.record["levels"].items():
                    with self.subTest(height=height):
                        model = kit / (row["name"] + ".fbx")
                        sidecar = model.with_suffix(".json")
                        original = sidecar.read_bytes()
                        changed = json.loads(original)
                        for target in (model, sidecar):
                            before = target.read_bytes()
                            target.write_bytes(b"replacement")
                            with self.assertRaisesRegex(ValueError, "Wrong FBX"):
                                shape.verify(kit)
                            target.write_bytes(before)
                        for z, reason in ((-1, "origins"), (2.1, "drift")):
                            changed["attach_m"]["smoke"][2] = z
                            row["sidecar"] = write(sidecar, changed)
                            refresh()
                            with self.assertRaisesRegex(ValueError, reason):
                                shape.verify(kit)
                        sidecar.write_bytes(original)
                        row["sidecar"] = shape.digest(sidecar)
                        refresh()
                        shape.verify(kit)
