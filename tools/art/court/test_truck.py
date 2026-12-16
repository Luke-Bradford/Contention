"""Exercise presentation-only paths without an engine or a Blender install."""
import json
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from truck_timing import (CONTACT, COVER_FRAMES, DOMAIN, END, FALL, FPS, IGNITION, LAND, POINT,
                          SPAN, SPOT, arc, fragment, sources, spring)
from truck_release import BATTLE, publish, record, review


class Motion(unittest.TestCase):
    def test_damped_suspension(self):
        self.assertEqual(spring(CONTACT-1), 0)
        self.assertGreater(spring(CONTACT+2), .5)
        self.assertLess(spring(CONTACT+8), 0)
        self.assertLess(abs(spring(END)), .001)

    def test_cover_manifest_matches_timeline(self):
        delivery = Path(__file__).with_name('truck_covers.json')
        states = json.loads(delivery.read_bytes())['states']
        self.assertEqual(len(states), 6)
        self.assertEqual(tuple(s['study_frame'] for s in states), COVER_FRAMES)
        self.assertEqual(len({s['sha256'] for s in states}), 6)
        self.assertEqual([s['mesh'] for s in states],
                         [f'SM_adc_logistics_cover_{i}' for i in range(6)])

    def test_contact(self):
        self.assertEqual(END, 7*FPS)
        self.assertLess(CONTACT, IGNITION)
        self.assertLess(IGNITION, FALL)
        self.assertLess(FALL, LAND)
        self.assertLess(LAND, END)
        self.assertEqual(arc(CONTACT, CONTACT, POINT, (1, 1, 1))[0], POINT)
        heights = [fragment(f)[2] for f in range(FALL, END+1)]
        self.assertGreater(heights[0], 2)
        self.assertGreaterEqual(min(heights), 0)
        self.assertLess(fragment(LAND)[2], .09)
        self.assertAlmostEqual(SPOT[2], .058)
        self.assertLess(SPOT[1], -2)
        emitters = list(sources())
        self.assertEqual(emitters[0][0], POINT)
        self.assertEqual(len(emitters), 13)
        for pos, radius, start, stop, _, _ in emitters:
            self.assertTrue(CONTACT <= start <= stop <= END)
            self.assertTrue(all(abs(a-b)+radius <= SPAN/2 for a, b in zip(pos, DOMAIN)))
            if pos[2] < 1:
                self.assertGreaterEqual(start, LAND)
        self.assertEqual(emitters[-3][0][:2], SPOT[:2])


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.court = Path(tmp.name).resolve()
        self.root = self.court/'Organic/TruckDamage'
        self.pin = self.court/'expected.json'
        self.index = self.root/'release.json'
        p = patch('truck_release.PIN', self.pin)
        p.start()
        self.addCleanup(p.stop)

    def fixture(self):
        self.root.mkdir(parents=True)
        for name, colour in [('intact', 'red'), ('damaged', 'blue')]:
            Image.new('RGB', (1024, 576), colour).save(self.root/(name+'.webp'))
        Image.new('RGB', (1920, 1080), 'green').save(self.root/'battle.png')
        (self.root/'truck.mp4').write_bytes(b'0000ftypMovie')
        self.index.write_text(json.dumps(record(self.root)))
        self.pin.write_bytes(self.index.read_bytes())

    def test_release(self):
        self.assertEqual(review(self.court), [])
        self.fixture()
        row, = review(self.root/'..'/'..')
        self.assertIn('TruckDamage/truck.mp4?v=', row['src'])
        self.assertIn('battle.png?v=', row['battle'])
        self.pin.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Unverified'):
            review(self.court)
        self.pin.write_bytes(self.index.read_bytes())
        (self.root/'truck.mp4').write_bytes(b'0000ftypOther')
        with self.assertRaisesRegex(ValueError, 'Unverified'):
            review(self.court)
        (self.root/'truck.mp4').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'Invalid truck'):
            review(self.court)
        self.pin.write_bytes(b'{')
        with self.assertRaisesRegex(ValueError, 'expected.json'):
            review(self.court)
        self.index.unlink()
        with self.assertRaisesRegex(ValueError, 'release.json'):
            review(self.court)

    def test_pair_size(self):
        self.fixture()
        for images in [('intact.webp',), ('intact.webp', 'damaged.webp', 'intact.webp')]:
            with patch('truck_release.FILES', images):
                with self.assertRaisesRegex(ValueError, 'exactly two'):
                    record(self.root)

    def test_pair(self):
        self.fixture()
        after = self.root/'damaged.webp'
        after.write_bytes((self.root/'intact.webp').read_bytes())
        with self.assertRaisesRegex(ValueError, 'Unchanged'):
            review(self.court)
        Image.new('RGB', (1024, 576), (254, 1, 1)).save(after, lossless=True)
        with self.assertRaisesRegex(ValueError, 'Unchanged'):
            review(self.court)
        after.write_bytes(b'not webp')
        with self.assertRaisesRegex(ValueError, 'Corrupt review image'):
            review(self.court)
        after.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or unreadable'):
            review(self.court)
        Image.new('RGB', (12, 8), 'blue').save(after)
        with self.assertRaisesRegex(ValueError, 'Check format'):
            review(self.court)

    def test_linked_file(self):
        self.fixture()
        file = self.root/'truck.mp4'
        actual = file.rename(self.court/'outside.mp4')
        try:
            file.symlink_to(actual)
        except OSError:
            # Windows test accounts may lack Create symbolic links privilege.
            actual.rename(file)
            with patch.object(Path, 'is_symlink', return_value=True):
                with self.assertRaisesRegex(ValueError, 'linked path'):
                    review(self.court)
            return
        with self.assertRaisesRegex(ValueError, 'linked path'):
            review(self.court)

    def test_encoder_failure_keeps_partial_output_private(self):
        shot = self.court/BATTLE
        shot.touch()
        for i in range(1, END+1):
            (self.court/f'{i:04}.png').touch()
        with patch('truck_release.subprocess.run', side_effect=CalledProcessError(1, 'ffmpeg')):
            with self.assertRaises(CalledProcessError):
                publish(self.court, shot, self.root, 'ffmpeg')
        self.assertFalse(self.root.parent.exists())
        self.root.parent.mkdir()
        with patch('truck_release.encode', side_effect=OSError('encode failed')):
            with self.assertRaisesRegex(OSError, 'encode failed'):
                publish(self.court, shot, self.root, 'ffmpeg')
        self.assertEqual(list(self.root.parent.iterdir()), [])
        with patch('truck_release.encode') as encode:
            publish(self.court, shot, self.root, 'ffmpeg')
            self.assertTrue(self.root.is_dir())
            nested = self.court/'new'/'Organic'/'TruckDamage'
            publish(self.court, shot, nested, 'ffmpeg')
            self.assertTrue(nested.is_dir())
            self.assertEqual(encode.call_count, 2)
        with self.assertRaises(FileExistsError):
            publish(self.court, shot, self.root, 'ffmpeg')

    def test_inputs(self):
        shot = self.court/BATTLE
        with self.assertRaisesRegex(ValueError, 'Expected'):
            publish(self.court, shot, self.root, 'ffmpeg')
        shot.touch()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            publish(self.court, shot, self.root, 'ffmpeg')
        self.assertFalse(self.root.exists())
