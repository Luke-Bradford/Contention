import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from combat_sockets import publish_sockets, roof_sites
from combat_vehicle_fx import CUES, LOOPS, frame, scorch


class VehicleArt(unittest.TestCase):
    def test_sockets_follow_the_authored_slope(self):
        vertices = np.array([[-1., -2., 1.], [1., -2., 2.], [1., 2., 2.], [-1., 2., 1.]])
        group = [(vertices, np.array([[0, 1, 2], [0, 2, 3]]), None)]
        sites = roof_sites(group, 4., [(.35, -.45)])
        self.assertEqual(sites[0][:2], [.35, -.45])
        self.assertGreaterEqual(len(sites), 2)
        for x, _, z in sites:
            self.assertAlmostEqual(z, 1.5+x/2, places=3)

    def test_socket_batch(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            live = root/'Vehicles'
            live.mkdir()
            path = live/'body.json'
            path.write_text('old')
            records = {path: {'test': True}}
            with self.assertRaises(ValueError):
                publish_sockets(root, records, {'body', 'other'})
            rename = Path.rename
            def fail_staged(src, dest):
                if src.name == 'Vehicles' and src.parent != root:
                    raise OSError()
                return rename(src, dest)
            with patch.object(Path, 'rename', fail_staged), self.assertRaises(OSError):
                publish_sockets(root, records, {'body'})
            self.assertEqual(path.read_text(), 'old')
            backup = publish_sockets(root, records, {'body'})
            self.assertEqual((backup/path.name).read_text(), 'old')
            self.assertEqual(json.loads(path.read_bytes()), records[path])

    def test_playback(self):
        self.assertEqual(CUES['penetration'][0], .15)
        for name in CUES:
            tiles = [frame(name, i)[''] for i in [63, 0, 1, 32]]
            for tile in tiles:
                self.assertEqual(tile.shape, (256, 256, 4))
                a = tile[..., 3]
                self.assertFalse(a[:8].any() or a[-8:].any() or a[:, :8].any() or a[:, -8:].any())
            last, first, second, middle = (tile[..., 3].astype(float) for tile in tiles)
            self.assertGreater(middle.max(), 40)
            self.assertGreater(first.max(), 40)
            if name in LOOPS:
                self.assertLess(np.mean(abs(last-first)), 2*np.mean(abs(second-first)))
            else:
                self.assertFalse(last.any())

    def test_decal(self):
        a = scorch()[..., 3]
        self.assertEqual(a.shape, (1024, 1024))
        self.assertGreater(a[512, 512], 90)
        self.assertFalse(a[:8].any() or a[-8:].any() or a[:, :8].any() or a[:, -8:].any())
