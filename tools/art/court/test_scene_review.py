"""Coverage for reel validation, standalone players and the animation sampler."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from scene_review import SCENES, inspectors, movies
from scene_reel import SCENES as TIMELINES, Scene, atlas, digest, display, tile, soft_foot


class Review(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.court = Path(folder.name).resolve()
        self.root = self.court/'Organic/Reel'

    def test_movie_selection_and_validation(self):
        self.assertEqual(movies(self.court), [])
        self.assertEqual(list(TIMELINES), list(SCENES))
        self.root.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'Missing or malformed'):
            movies(self.court)
        pins = {}
        for key in SCENES:
            file = self.root/(key+'.mp4')
            file.write_bytes(b'0000ftyp'+key.encode())
            pins[key] = dict(sha256=digest(file), bytes=file.stat().st_size)
        pin = self.court/'pin.json'
        pin.write_text(json.dumps(pins))
        record = self.root/'reel.json'
        with patch('scene_review.PIN', pin):
            record.write_text('[]')
            with self.assertRaisesRegex(ValueError, 'Missing or malformed'):
                movies(self.court)
            record.write_bytes(pin.read_bytes())
            self.assertEqual([m['key'] for m in movies(self.court)],
                             ['pickup', 'truck', 'armour', 'cottage'])
            original = file.read_bytes()
            file.write_bytes(b'0000ftypchanged')
            with self.assertRaisesRegex(ValueError, 'Check movie'):
                movies(self.court)
            file.write_bytes(original)
            pins['pickup']['bytes'] += 1
            record.write_text(json.dumps(pins))
            with self.assertRaisesRegex(ValueError, 'Unverified'):
                movies(self.court)
            pin.write_bytes(record.read_bytes())
            with self.assertRaisesRegex(ValueError, 'Check movie pickup'):
                movies(self.court)
            pins['pickup']['bytes'] -= 1
            file.unlink()
            pin.write_text(json.dumps(pins))
            record.write_bytes(pin.read_bytes())
            with self.assertRaisesRegex(ValueError, 'Missing movie'):
                movies(self.court)
            del pins['cottage']
            pin.write_text(json.dumps(pins))
            record.write_bytes(pin.read_bytes())
            with self.assertRaisesRegex(ValueError, 'Incomplete effects scene list'):
                movies(self.court)

    def test_inspector_compatibility(self):
        combat = self.court/'Combat'
        for folder in ('Followup', 'Kills'):
            root = combat/folder
            root.mkdir(parents=True)
            manifest = root/(folder.lower()+'.json')
            manifest.write_text(json.dumps(dict(effects=[dict(name='test', duration_s=.5)])))
        inspectors(combat)
        for path in (combat, combat/'Kills', combat/'Followup'):
            page = (path/'index.html').read_text(encoding='utf8')
            self.assertEqual(page.count('Import/Textures/'), int(path == combat))
            self.assertIn('Back to gallery', page)
            self.assertIn('let running=false', page)
        manifest.write_text(json.dumps(dict(effects=[dict(name='../bad', duration_s=.5)])))
        with self.assertRaisesRegex(ValueError, 'Check sheet list'):
            inspectors(combat)

    def test_put_preserves_cached_atlas(self):
        self.addCleanup(atlas.cache_clear)
        file = self.court/'sheet.png'
        Image.new('RGBA', (256, 256), (155, 96, 12, 230)).save(file)
        scene = Scene.__new__(Scene)
        scene.used = set()
        scene.project = lambda pos: (128, 128, 256)
        for colour in ('sRGB', 'linear emissive'):
            with self.subTest(colour=colour):
                row = dict(duration_s=1, loop=True, colour=colour, pivot_uv=(.5, .5))
                scene.sheets = {'fire_loop': (row, file, digest(file))}
                cached = atlas(file, colour == 'linear emissive')
                before = cached.tobytes()
                outputs = []
                for _ in range(2):
                    scene.image = Image.new('RGB', (256, 256))
                    scene.put('fire_loop', 0, (0, 0, 0), 1, 1, 1)
                    self.assertIsNotNone(scene.image.getbbox())
                    self.assertEqual(scene.image.getpixel((128, 255)), (0, 0, 0))
                    outputs.append(scene.image.tobytes())
                    self.assertEqual(cached.tobytes(), before)
                self.assertEqual(*outputs)

    def test_emissive_sampling_and_timing(self):
        self.assertEqual([display(i) for i in (0, 128, 255)], [0, 188, 255])
        img = Image.new('RGBA', (2048, 2048))
        img.putpixel((0, 0), (128, 0, 0, 42))
        img.putpixel((0, 1024), (0, 255, 0, 255))
        file = self.court/'tile.png'
        img.save(file)
        row = dict(duration_s=2, loop=False, colour='linear emissive')
        sheet = row, file, digest(file)
        self.assertIsNone(tile(sheet, -.01))
        self.assertEqual(tile(sheet, 0).getpixel((0, 0)), (188, 0, 0, 42))
        self.assertEqual(tile(sheet, 1).getpixel((0, 0)), (0, 255, 0, 255))
        self.assertIsNone(tile(sheet, 2))
        row['loop'] = True
        self.assertEqual(tile(sheet, 2).tobytes(), tile(sheet, 0).tobytes())
        self.assertEqual(soft_foot(4).getpixel((128, 255)), 0)
        self.assertEqual(soft_foot(4).getpixel((128, 180)), 255)
