"""Verify the new contact table and mounting envelope without Unreal or Blender."""

from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch
import runpy

import numpy as np

from ardent_export import raw
from ardent_panel import rack
from pannier_mesh import cage, guards, load
import keel_skin
from pannier_skin import recoat, CUT, EDGE, LOAD, PINS, SAG


class Pannier(unittest.TestCase):
    def test_geometry(self):
        pins = json.loads(Path(__file__).with_name("pannier_release.json").read_bytes())
        cargo = load()
        self.assertEqual(sha256(raw(cargo)).hexdigest(), pins["surface"])
        for part, mesh, record in zip(("Cage", "Load", "Carrier"), (cage(), cargo, guards()), pins["meshes"], strict=True):
            self.assertEqual(record["name"], "SM_Pannier_" + part)
            self.assertEqual(record["local_yaw_deg"], -90)
            self.assertEqual(record["slots"], ["Enamel"])
            self.assertEqual(len(mesh.tri), record["triangles"] * 3)
            xyz = np.asarray(mesh.p)[:, [1, 0, 2]] * [-1, -1, 1]
            np.testing.assert_allclose([xyz.min(0), xyz.max(0)], record["bounds"], atol=1.e-5)
            v = xyz[np.asarray(mesh.tri)].reshape(-1, 3, 3)
            a, b, c = v.transpose(1, 0, 2)
            self.assertGreater(np.linalg.norm(np.cross(b-a, c-a), axis=1).min(), 1.e-8)
        self.assertEqual(len(rack().tri), 8216 * 3)

    def test_mounts(self):
        p = np.asarray(load().p)
        # Run 13 has a tall aerial at 2.63 m radius. Keep the hanging load
        # inside the turn and well above the highest deck fitting in its path.
        self.assertLess(np.linalg.norm(p[:, :2], axis=1).max(), 2.46)
        rear = p[p[:, 0] < -2.04]
        self.assertGreater(rear[:, 2].min(), .42)
        parcels = p[p[:, 0] > -1.92]
        for group in (parcels[parcels[:, 1] < -.42], parcels[parcels[:, 1] >= -.42]):
            self.assertGreaterEqual(group[:, 2].min(), .72)
            self.assertLess(group[:, 2].min(), .73)
        for y in (-.645, .437):
            distance = np.linalg.norm(p-[-1.949, y, .923], axis=1)
            self.assertLess(distance.min(), .026)

    def test_reapply(self):
        original = "pre" + keel_skin.DRIVING + keel_skin.TURRET[0] + "post"
        code = recoat(original)
        self.assertNotEqual(code, original)
        self.assertEqual(code, recoat(code))
        for invalid in (keel_skin.DRIVING, original + original, code + code):
            with self.assertRaises(ValueError):
                recoat(invalid)

    def test_failed_import(self):
        helpers = {name: MagicMock() for name in ("unreal", "ardent_import", "brew", "vale_hauler_import")}
        with patch.dict("sys.modules", helpers):
            module = runpy.run_path(str(Path(__file__).with_name("pannier_import.py")))
        create = module["create"]
        root = module["DEST"] + "/"
        tasks = [(k, k, {"triangles": 3}) for k in ("Cage", "Load", "Carrier")]
        assets = MagicMock()
        assets.does_asset_exist.side_effect = lambda path: path.endswith("SM_Pannier_Carrier")
        with self.assertRaises(FileExistsError):
            create(tasks, assets)
        helpers["ardent_import"].finish.assert_not_called()
        assets.delete_asset.assert_not_called()
        assets.does_asset_exist.side_effect = [False]*6 + [True]*4
        assets.delete_asset.side_effect = [RuntimeError("locked"), True, True, True]
        helpers["ardent_import"].finish.return_value.get_path_name.return_value = "ok"
        helpers["vale_hauler_import"].import_part.side_effect = [
            {"triangles": 3, "materials": ["ok"]}, ValueError("failed FBX")]
        with self.assertRaisesRegex(ValueError, "failed FBX"):
            create(tasks, assets)
        self.assertEqual([c.args[0] for c in assets.delete_asset.call_args_list],
                         [root + prefix + "Pannier_" + kind for kind in ("Load", "Cage")
                          for prefix in ("SM_", "M_")])

    def test_cut_and_stain_share_position(self):
        self.assertIn(EDGE, SAG)
        self.assertIn(EDGE, CUT)
        self.assertIn(EDGE, LOAD)
        for pin in PINS:
            self.assertIn(pin, CUT)
            self.assertIn(pin, SAG)


if __name__ == "__main__":
    unittest.main()
