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

    def test_ignores_bad_faces_without_losing_valid_roofs(self):
        v = np.array([[-1., -2., 1.], [1., -2., 2.], [1., 2., 2.], [-1., 2., 1.],
                      [0., 0., 0.], [.0001, 0., 0.], [0., .0001, 0.], [np.nan, 0., 0.]])
        good = np.array([[0, 1, 2], [0, 2, 3]])
        bad = np.array([[4, 5, 6], [0, 0, 0], [0, 7, 2]])
        baseline = roof_sites([(v, good, None)], 4., [])
        with np.errstate(all='raise'):
            mixed = [(v, np.vstack((bad, good[:1])), None), (v, good[1:], None)]
            self.assertEqual(roof_sites(mixed, 4., []), baseline)
            with self.assertRaisesRegex(ValueError, 'No roof geometry'):
                roof_sites([(v, bad, None)], 4., [])

    def test_failed_rollback_reports_both_errors_and_backup(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            live = root/'Vehicles'
            live.mkdir()
            path = live/'body.json'
            path.write_text('old')
            rename = Path.rename

            def fail_after_backup(src, dst):
                if src == live:
                    return rename(src, dst)
                raise OSError('rollback denied' if src.parent == root else 'publish denied')

            with patch.object(Path, 'rename', fail_after_backup), self.assertRaises(RuntimeError) as cm:
                publish_sockets(root, {path: {'test': True}}, {'body'})
            backup, = root.glob('Vehicles.previous-*')
            for detail in ('publish denied', 'rollback denied', str(backup), str(live)):
                self.assertIn(detail, str(cm.exception))
            self.assertEqual((backup/path.name).read_text(), 'old')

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
