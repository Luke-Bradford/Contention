"""A Spur sheet keeps the same skins, pose and supports after a loss."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

from ardent_take import batches
import spur_export
import spur_ground
import spur_sheet
import spur_skin


class SideSheets(unittest.TestCase):
    def test_batches(self):
        self.assertEqual(batches(["plate"], [0]*14), (("plate",), (0,)*14))
        pair = spur_sheet.NAMES, spur_sheet.BANK
        self.assertEqual(batches(*pair), pair)
        for slots in ([0]*13, [0]*15, [1]*14, [-1]*14, [0.]*14):
            with self.assertRaises(ValueError):
                batches(["plate"], slots)
        with self.assertRaises(ValueError):
            batches(["plate", "plate"], [0]*14)

    def test_release(self):
        pins = json.loads(Path(__file__).with_name("spur_release.json").read_bytes())
        self.assertEqual(len(pins), 11)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "contact"
            spur_export.tables(root)
            self.assertEqual({p.name for p in root.iterdir()},
                             {"spur_shape.h", "Deep.raw", "Lift.raw", "Fold.raw"})
            for p in root.iterdir():
                self.assertEqual(sha256(p.read_bytes()).hexdigest(), pins[p.name])
            with self.assertRaises(FileExistsError):
                spur_export.tables(root)

    def test_shapes(self):
        self.assertEqual(len(spur_sheet.BANK), 14)
        for side in (0, 7):
            self.assertEqual(set(spur_sheet.BANK[side:side+7]), {0, 1, 2})
        for k in range(3):
            mesh = spur_sheet.sheet(k)
            centre, faces, supports = spur_export.supports(mesh)
            self.assertEqual(len(mesh.p), len(mesh.rgb))
            self.assertTrue(np.isfinite(centre).all() and np.isfinite(faces).all())
            self.assertEqual(faces.shape, (532, 3, 3))
            self.assertLessEqual(len(supports), 64)
            self.assertLess(np.abs(faces[:, :, 0]).max(), 48.5)
            self.assertTrue(91. < faces[:, :, 2].min() + 124. < 104.)
            # Include the middle of curled edges. An earlier hull sample
            # missed it by more than a centimetre on a sloped landing.
            self.assertEqual(len(mesh.hem), 26)
            for v in np.asarray(mesh.hem) * 100.:
                self.assertTrue((supports == v).all(axis=1).any())
                self.assertTrue((faces == v).all(axis=2).any())

    def test_contact_marks(self):
        ground = SimpleNamespace(height=lambda x, y: .07*x + .1*y)
        take = SimpleNamespace(path=[(0., 0.), (1., 3.), (5., 1.)], impacts=[])
        self.assertFalse(list(spur_ground.contacts(ground, take)))
        for tick in (0, len(take.path)):
            take.impacts = [(tick, 200, 125, 540, 0)]
            with self.assertRaises(ValueError):
                list(spur_ground.contacts(ground, take))
        take.impacts = [(1, 200, 125, 540, 0), (2, 350, -620, 935, 0)]
        marks = list(spur_ground.contacts(ground, take))
        self.assertEqual([tick for tick, mesh in marks], [1, 2])
        for (_, mesh), (_, _, cx, cy, _) in zip(marks, take.impacts, strict=True):
            self.assertEqual(len(mesh.tri), 192 * 3)
            x, y, z = np.array(mesh.p).T
            offset = z - ground.height(x, y)
            self.assertAlmostEqual(offset.min(), -.009)
            self.assertTrue(.035 < offset.max() <= .068)
            self.assertLess(np.hypot(x - cx*.01, y - cy*.01).max(), 1.)
        self.assertEqual(marks[0][1].p, next(spur_ground.contacts(ground, take))[1].p)
        # The first mark follows the sheet, even on a slope.
        self.assertGreater(np.mean(np.asarray(marks[0][1].p)[:, 1]), 5.45)

    def test_clearance(self):
        ground = SimpleNamespace(height=lambda x, y: .2*x + .5*y)
        # Local X points along world Y. The high side of the slope clears
        # the edge by 1 cm after the second pose lifts the plate.
        poses = [(100., 200., z, 0., 1., 0., -1., 0., 0., 0., 0., 1.)
                 for z in (139., 141.)]
        gaps = list(spur_ground.clearances(ground, [(0., 0., 0.), (.4, 0., 0.)], poses))
        np.testing.assert_allclose(gaps, [-10., 10.])

    def test_soil_space(self):
        for code in (spur_skin.DRIVING, spur_skin.WRECK):
            self.assertIn(spur_skin.DIRT, code)
            self.assertEqual(code.count("Texture2DSample("), 2)
            self.assertNotIn("float line ", code)
        self.assertIn("float3 local = p;", spur_skin.DRIVING)
        self.assertIn("float3 local = float3(p.y,-p.x,p.z);", spur_skin.WRECK)
        self.assertIn("length(r.xy)", spur_skin.WRECK)
