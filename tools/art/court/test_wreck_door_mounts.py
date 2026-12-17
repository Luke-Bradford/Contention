"""Public checks for a survivor losing the same door in each pose."""
import json
from pathlib import Path
import unittest

import numpy as np

from door_geometry import DOORS, hinge
from wreck_door_mounts import mounts, unpose
from wreck_records import socket_cm


class WreckDoors(unittest.TestCase):
    def test_kit_yaw_and_disabled_lean(self):
        pose = np.eye(4)
        c, s = np.cos(.053), np.sin(.053)
        pose[1:3, 1:3] = [[c, -s], [s, c]]
        pose[2, 3] = -.102
        for key, p in mounts(pose).items():
            np.testing.assert_allclose(unpose(p, pose), hinge(key))
            x, y, z = socket_cm(dict(turret_ring_m=p.tolist()))
            expected = pose[:3, :3] @ hinge(key) + pose[:3, 3]
            np.testing.assert_allclose([y, -x, z], expected*[100, -100, 100])
        pose[0, 0] = -1
        with self.assertRaises(ValueError):
            mounts(pose)

    def test_torn_deck_cuts(self):
        path = Path(__file__).with_name('wreck_door_faces.json')
        rows = json.loads(path.read_bytes())
        self.assertEqual(set(rows), {f'{f}_ltv_knocked_out_lod0' for f in ('adc', 'edp')})
        for row in rows.values():
            self.assertRegex(row['sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(set(row['doors']), set(DOORS))
            taken = set()
            for chunks in row['doors'].values():
                for start, stop in chunks:
                    self.assertTrue(0 <= start < stop)
                    self.assertTrue(taken.isdisjoint(range(start, stop)))
                    taken.update(range(start, stop))


if __name__ == '__main__':
    unittest.main()
