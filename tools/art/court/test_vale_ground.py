import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from vale_ground import PPM, bands, export, noise


class Ground(unittest.TestCase):
    def setUp(self):
        self.y, self.x = np.indices((63, 1024), 'f')/4
        self.masks = np.zeros((*self.x.shape, 3), 'uint8')
        self.palette = np.full_like(self.masks, 125)
        self.meadow = np.full_like(self.x, np.nan)

    def bake(self, sl=slice(None)):
        return bands(self.x[sl], self.y[sl], self.palette[sl], self.masks[sl], self.meadow[sl])

    def test_seam(self):
        for full, bottom in zip(self.bake(), self.bake(slice(17, None))):
            np.testing.assert_array_equal(full[17:], bottom)

    def test_scales(self):
        for length in (.3, .83, 2.7, 10):
            a = noise(self.x, self.y, length, 187)
            self.assertGreater(np.std(a), .22)
            for period in (4, 8, 16, 32, 64):
                self.assertGreater(np.std(a[:, period*4:]-a[:, :-period*4]), .09)

    def test_surface(self):
        colour, dry = self.bake()
        self.masks[..., 1:] = 255
        mud, wet = self.bake()
        self.assertLess(wet[..., 0].mean(), dry[..., 0].mean()*.3)
        self.assertGreater(wet[..., 1:].mean(), dry[..., 1:].mean())
        self.assertLess(mud.mean(), colour.mean())

    def test_rows_follow_bearing(self):
        self.meadow.fill(0)
        a = self.bake()[0]
        self.meadow.fill(np.pi/2)
        self.assertGreater(np.std(self.bake()[0].astype(float)-a), 5)


class GroundExport(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.plan = self.folder/'map.json'
        self.plan.write_bytes(b'{"terrain":[]}')
        self.record = dict(map_sha256=self.digest(self.plan), pixels_per_m=PPM,
                           masks=['verge', 'wear', 'puddle'], origin='southwest')
        for name in ('parcels', 'edges'):
            self.mask(name, 'RGB', 8)
        size = patch('vale_ground.SIZE', 8)
        size.start()
        self.addCleanup(size.stop)

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def mask(self, name, mode, size):
        path = self.folder/(name+'.png')
        Image.new(mode, (size, size)).save(path)
        self.record[name] = dict(file=path.name, sha256=self.digest(path))

    def bake(self, **changes):
        (self.folder/'edges.json').write_text(json.dumps(self.record | changes), encoding='utf-8')
        export(self.folder, self.plan)

    def test_record(self):
        for change in (dict(map_sha256='other'), dict(pixels_per_m=1),
                       dict(masks=['wear', 'verge', 'puddle']), dict(origin='northwest')):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'matching'):
                self.bake(**change)
        self.plan.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'terrain'):
            self.bake(map_sha256=self.digest(self.plan))

    def test_images(self):
        for key in ('parcels', 'edges'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.bake(**{key: dict(self.record[key], sha256='other')})
        for mode, size in [('L', 8), ('RGB', 7)]:
            self.mask('edges', mode, size)
            with self.assertRaisesRegex(ValueError, 'full-size RGB'):
                self.bake()

    def test_publication(self):
        self.bake()
        record = self.folder/'ground.json'
        original = record.read_bytes()
        for key in ('albedo', 'substrate'):
            image = json.loads(original)[key]
            self.assertEqual(image['sha256'], self.digest(self.folder/image['file']))
        replace = Path.replace
        for target in ('albedo.tmp', 'substrate.tmp', 'ground.tmp'):
            def fail(path, destination):
                if path.name == target:
                    raise OSError('interrupted')
                return replace(path, destination)

            with patch.object(Path, 'replace', fail), self.assertRaisesRegex(OSError, 'interrupted'):
                self.bake()
            self.assertEqual(list(self.folder.glob('*.tmp')), [])
            self.assertEqual(record.read_bytes(), original)
