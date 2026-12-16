"""Check both manifests, local release pins and preservation of the previous viewer."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cab_review as review


class CabReview(unittest.TestCase):
    def test_release(self):
        for names, record in [(review.HOT, 'cab_review'), (review.COLD, 'bodywork_review')]:
            expected = json.loads((review.HERE/(record+'.json')).read_bytes())
            self.assertEqual(set(expected), names)
            self.assertEqual(len(set(expected.values())), len(expected))
            for digest in expected.values():
                self.assertRegex(digest, '^[0-9a-f]{64}$')
        self.assertEqual(len(review.HOT), 6)
        self.assertEqual(len(review.COLD), 13)
        self.assertEqual(set(review.TILES), set(review.RECT))
        self.assertEqual((review.FINISH, review.FPS), (216, 24))

    def test_media(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            site = root/'Art'
            site.mkdir()
            (site/'index.html').write_text('site')
            organic = root/'Court/Organic'
            for label, names, rec in [('CabFire', review.HOT, 'cab_review'),
                                      ('Bodywork', review.COLD, 'bodywork_review')]:
                directory = organic/label/'review'
                directory.mkdir(parents=True)
                pins = {}
                for name in names:
                    data = (b'0000ftyp' if name.endswith('.mp4') else b'RIFF0000WEBP')+name.encode()
                    (directory/name).write_bytes(data)
                    pins[name] = sha256(data).hexdigest()
                (root/(rec+'.json')).write_text(json.dumps(pins))
            hot = organic/'CabFire'
            template = (review.HERE/'cab_review.html').read_bytes()
            (root/'cab_review.html').write_bytes(template)
            with patch.object(review, 'HERE', root), patch.object(review, 'validate'), patch.object(review, 'check_assets'):
                review.publish(hot)
                page = site/'cab-fire.html'
                initial = page.read_bytes()
                self.assertNotIn(b'__FIRE__', initial)
                self.assertNotIn(b'__MEDIA__', initial)
                self.assertIn(b'40.mp4', initial)
                self.assertIn(b'150-120.webp', initial)
                for media in [hot/'review/150.webp', organic/'Bodywork/review/truck.mp4']:
                    good = media.read_bytes()
                    for bad in (b'bad', good+b'drift'):
                        media.write_bytes(bad)
                        with self.assertRaises(ValueError):
                            review.publish(hot)
                        self.assertEqual(page.read_bytes(), initial)
                    media.write_bytes(good)
                (root/'cab_review.html').write_bytes(template+b'__FIRE__')
                with self.assertRaisesRegex(ValueError, 'template'):
                    review.publish(hot)
                self.assertEqual(page.read_bytes(), initial)
                self.assertEqual(list(site.glob('cab-*.new')), [])

    def test_wrong_inputs_before_new_release(self):
        from PIL import Image
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = root/review.TILES[40]
            bad.mkdir()
            Image.new('RGB', (16, 16)).save(bad/'0001.png')
            with self.assertRaisesRegex(ValueError, 'dimensions'):
                review.encode(root, 'not-run', root/'review')
            self.assertFalse((root/'review').exists())

    def test_encode_retry(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            dest = root/'review'

            def partial(_root, _ffmpeg, stage):
                stage.mkdir()
                (stage/'40.mp4').write_bytes(b'0000ftyp')
                raise RuntimeError('injected failure')

            def complete(_root, _ffmpeg, stage):
                stage.mkdir()
                for name in review.HOT:
                    (stage/name).write_bytes(b'0000ftyp' if name.endswith('.mp4') else b'RIFF0000WEBP')

            with patch.object(review, 'encode_files', partial):
                with self.assertRaisesRegex(RuntimeError, 'injected'):
                    review.encode(root, 'unused', dest)
            self.assertEqual(list(root.iterdir()), [])
            real_open = Path.open

            def fail_copy(path, mode='r', *args, **kwargs):
                if path.name == 'close.webp' and mode == 'xb':
                    raise OSError('injected copy failure')
                return real_open(path, mode, *args, **kwargs)

            with patch.object(review, 'encode_files', complete):
                with patch.object(Path, 'open', fail_copy), self.assertRaisesRegex(OSError, 'copy failure'):
                    review.encode(root, 'unused', dest)
                self.assertEqual(list(root.iterdir()), [])
                review.encode(root, 'unused', dest)
                with self.assertRaises(FileExistsError):
                    review.encode(root, 'unused', dest)
            self.assertEqual(set(review.hashes(dest, review.HOT)), review.HOT)
            (dest/'150.mp4').unlink()
            with self.assertRaisesRegex(ValueError, 'missing 150.mp4'):
                review.hashes(dest, review.HOT)

    def test_concurrent_destination(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()/'new'
            dest = root/'review'

            def raced(_root, _ffmpeg, stage):
                stage.mkdir()
                for name in review.HOT:
                    (stage/name).write_bytes(b'0000ftyp' if name.endswith('.mp4') else b'RIFF0000WEBP')
                dest.mkdir()

            with patch.object(review, 'encode_files', raced), self.assertRaises(FileExistsError):
                review.encode(root, 'unused', dest)
            self.assertEqual(list(dest.iterdir()), [])
            self.assertEqual(list(root.iterdir()), [dest])

    def test_competing_file_survives_rollback(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            dest = root/'review'

            def staged(_root, _ffmpeg, stage):
                stage.mkdir()
                for name in review.HOT:
                    (stage/name).write_bytes(b'0000ftyp' if name.endswith('.mp4') else b'RIFF0000WEBP')

            def interrupted(_source, stream):
                stream.write(b'partial')
                (dest/'unrelated').write_bytes(b'other writer')
                raise OSError('original copy error')

            with (patch.object(review, 'encode_files', staged),
                  patch.object(review, 'copyfileobj', interrupted),
                  self.assertRaisesRegex(OSError, 'original copy error')):
                review.encode(root, 'unused', dest)
            self.assertEqual(list(dest.iterdir()), [dest/'unrelated'])
            self.assertEqual((dest/'unrelated').read_bytes(), b'other writer')

    def test_wrong_release_path(self):
        with TemporaryDirectory() as folder:
            for path in (Path(folder).resolve(), Path(folder)/'Court/Organic/Trial'):
                with self.assertRaisesRegex(ValueError, 'pinned'):
                    review.publish(path)

    def test_texture_pins(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            kit = dict(unit='test', front='-Y', parts=dict(crushed=dict(sha256='body')))
            (root/'bodywork.json').write_text(json.dumps(kit))
            identity = dict(unit='test', front='-Y', body_sha256='body', presentation_only=True)
            for name, release, key in [('cab_fire', 'Assets', 'file'), ('cab_loop', 'Loop', 'texture')]:
                asset = root/release
                asset.mkdir()
                content = name.encode()
                doc = {key: 'image.png', 'sha256': sha256(content).hexdigest()}
                data = json.dumps(identity | ({'decal': doc} if key == 'file' else doc))
                (root/(name+'.json')).write_text(data)
                (asset/(name+'.json')).write_text(data)
                (asset/'image.png').write_bytes(content)
            folder = root/'Rising'
            folder.mkdir()
            files = {'one.png': sha256(b'smoke').hexdigest()}
            for source in (folder, root):
                (source/'cab_smoke.json').write_text(json.dumps(dict(sha256=files, **identity)))
            (folder/'one.png').write_bytes(b'smoke')
            with patch.object(review, 'HERE', root):
                review.check_assets(root)
                for name in ('cab_fire', 'cab_loop', 'cab_smoke'):
                    file = root/(name+'.json')
                    good = file.read_bytes()
                    file.write_text(json.dumps(dict(json.loads(good), body_sha256='other')))
                    with self.assertRaisesRegex(ValueError, 'bodywork mesh'):
                        review.check_assets(root)
                    file.write_bytes(good)
                (folder/'one.png').write_bytes(b'wrong')
                with self.assertRaisesRegex(ValueError, 'texture'):
                    review.check_smoke(root)
                (folder/'one.png').write_bytes(b'smoke')
                (root/'Loop/image.png').write_bytes(b'wrong')
                with self.assertRaisesRegex(ValueError, 'texture'):
                    review.check_assets(root)
                (root/'Assets/cab_fire.json').write_text('{}')
                with self.assertRaisesRegex(ValueError, 'revision'):
                    review.check_assets(root)
