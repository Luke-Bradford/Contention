"""Numerical checks for the Vale finish. No editor or private files required."""
from hashlib import sha256
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_intact import atlas, centroid, charts, new_package, spill
from vale_intact_review import review


class IntactTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(axis=0, bounds_m=[[-5, -3, 0], [5, 3, 8]],
                           wash=.84, phase=3.13, gap_m=.5,
                           gutters=[[[-5, 3, 6], [0, 3.09, 5.74]], [[.5, 3, 6], [5, 3, 6]]])

    def test_publish_after_success(self):
        with TemporaryDirectory() as root:
            target = Path(root)/'trial'
            with self.assertRaisesRegex(RuntimeError, 'test export'):
                with new_package(target) as stage:
                    (stage/'partial').touch()
                    raise RuntimeError('test export')
            self.assertEqual(list(Path(root).iterdir()), [])
            with new_package(target) as stage:
                (stage/'done').touch()
                self.assertFalse(target.exists())
            with self.assertRaises(FileExistsError):
                with new_package(target):
                    self.fail('Overwrote existing delivery')
            self.assertTrue((target/'done').is_file())

    def test_published_set(self):
        root = Path(__file__).resolve().parent
        release = json.loads((root/'vale_intact_release.json').read_bytes())
        self.assertEqual(len(release), 45)
        self.assertEqual(sum(item['broken'] for item in release.values()), 7)
        for key, item in release.items():
            self.assertEqual(item['mesh'], 'SM_Vale_'+key)
            self.assertEqual(set(item), {'mesh', 'sha256', 'record', 'texture', 'broken'})
        for field in ('sha256', 'record', 'texture'):
            hashes = {item[field] for item in release.values()}
            self.assertEqual(len(hashes), 45)
            for digest in hashes:
                self.assertRegex(digest, r'^[0-9a-f]{64}$')

    def test_l_shaped_pivot(self):
        points = [[498, 372], [508, 372], [508, 384], [488, 384], [488, 378], [498, 378]]
        for polygon in (points, points[::-1]):
            np.testing.assert_allclose(centroid(polygon), [499+2/3, 379])
        with self.assertRaises(ValueError):
            centroid([[1, 1], [1, 2], [1, 3]])

    def test_projection(self):
        normals = np.array([[0, 0, 1], [0, -1, 0], [0, 1, 0], [-1, 0, 0], [1, 0, 0]])
        bounds = self.record['bounds_m']
        points = np.tile([0., 0., 4.], (5, 1))
        uv = charts(points, normals, normals[:, 2] > 0, bounds)
        np.testing.assert_allclose(uv, [[.5, .75], [.25, .125], [.75, .125],
                                        [.25, .375], [.75, .375]])
        points[1, 0] = np.nan
        with self.assertRaises(ValueError):
            charts(points, normals, normals[:, 2] > 0, bounds)

    def test_actual_gutter_break(self):
        record = self.record
        self.assertIsNotNone(spill(record))
        wet = atlas('west_1', record, False)
        dry = atlas('west_1', dict(record, gap_m=0), False)
        # Gutter damage on the positive Y wall must not stain the opposite wall or roof.
        self.assertTrue(np.any(wet[:128, 256:] < dry[:128, 256:]))
        np.testing.assert_array_equal(wet[:128, :256], dry[:128, :256])
        np.testing.assert_array_equal(wet[128:], dry[128:])
        record['gutters'][0][-1][1] = -3
        self.assertIsNone(spill(record))
        np.testing.assert_array_equal(atlas('west_1', record, False),
                                      atlas('west_1', dict(record, gap_m=0), False))
        self.assertFalse(np.array_equal(dry, atlas('west_1', dict(record, gutters=[]), False)))

    def test_local_comparison(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            folder = base/'Intact'
            (folder/'preview').mkdir(parents=True)
            (folder/'intact.json').write_text('{}')
            (base/'buildings-full').mkdir()
            for directory in (base/'buildings-full', folder/'preview'):
                for frame in ('village-150.png', 'plots-40.png'):
                    (directory/frame).touch()
            rows = [dict(id=key, author='A & B', photo='photo.jpg',
                         source='https://example.org/a', license='CC BY 4.0',
                         license_url='https://example.org/b') for key in ('town-1', 'village-1')]
            (base/'credits.json').write_text(json.dumps(rows))
            (base/'photo.jpg').touch()
            review(folder, base)
            page = (folder/'index.html').read_text(encoding='utf8')
            self.assertEqual(page.count('A &amp; B'), 2)
            self.assertNotIn('@plots-40-', page)
            self.assertNotIn('@village-150-', page)
            (folder/'preview/plots-40.png').unlink()
            with self.assertRaises(FileNotFoundError):
                review(folder, base)
            self.assertEqual((folder/'index.html').read_text(encoding='utf8'), page)

    def test_stable_per_plot(self):
        ref = atlas('byre', self.record, True)
        self.assertEqual(sha256(ref.tobytes()).hexdigest(),
                         '4f64a67f222052d5e7b0732a9c5ca830d55570b74febbe1b0bca0a534593068b')
        self.assertEqual(sha256(atlas('west_1', self.record, False).tobytes()).hexdigest(),
                         '245dadd11975403754218d8b53416ada0fbd6e3a0582f6de906f56aacfc17686')
        self.assertEqual(ref.dtype, np.uint8)
        self.assertGreater(ref.min(), 0)
        self.assertGreater(ref.std(), 15)
        np.testing.assert_array_equal(ref, atlas('byre', self.record, True))
        self.assertFalse(np.array_equal(ref, atlas('barn', self.record, True)))
        self.assertFalse(np.array_equal(ref, atlas('byre', self.record, False)))
