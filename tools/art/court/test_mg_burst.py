"""Cue layout, filtered footprints, volume projections and event-to-audio alignment."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import mg_burst as mg
from mg_check import response
import mg_cuts as sound


class Burst(unittest.TestCase):
    def test_every_cell_is_independently_addressable(self):
        doc = mg.layout()
        picks = []
        for c in doc['clips']:
            front = c['view'] == 'front'
            self.assertEqual(c['start'], 12*c['take']+6*front)
            self.assertEqual(c['pivot_uv'], (.5, .5 if front else 246/256))
            picks.extend(range(c['start'], c['start']+c['count']))
        picks.extend(row['cell'] for row in doc['streaks'].values())
        # Include the half-precision instance upload.
        self.assertEqual([int(float(np.float16((k+.5)/64))*63.99) for k in picks], list(range(64)))
        self.assertEqual(doc['duration_s'], .060)
        self.assertLess(doc['duration_s']*1000, sound.GAP_MS)

    def test_existing_release_rejected_before_baking(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mg, 'eddies') as build:
            with self.assertRaises(FileExistsError):
                mg.render(Path(tmp))
            build.assert_not_called()

    def test_keep_concurrently_published_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'release'
            with self.assertRaises(FileExistsError):
                with mg.release(out) as stage:
                    (stage/'burst.json').write_bytes(b'ours')
                    with mg.release(out) as other:
                        (other/'burst.json').write_bytes(b'first')
            self.assertEqual((out/'burst.json').read_bytes(), b'first')
            self.assertEqual(list(Path(tmp).iterdir()), [out])

    def test_paired_views_and_fade(self):
        field = mg.eddies(mg.SEEDS[0])
        pulse = mg.gas(0, 0, field)
        tail = mg.gas(0, 5, field)
        for axis in (0, 1):
            a = mg.project(pulse, axis, 0)[..., 3]
            b = mg.project(tail, axis, 5)[..., 3]
            self.assertGreater(a[128 if axis == 0 else 242, 128], 180)
            self.assertFalse(a[mg.EDGE == 0].any())
            self.assertLess(b.max(), .06*a.max())

    def test_short_streak_has_direction_and_stays_in_its_cell(self):
        core = mg.streak('core')
        self.assertGreater(core[210, 128, 3], 1.75*core[50, 128, 3])
        self.assertTrue(np.all(core[..., :3] == 255))
        streaks = np.stack([mg.streak(k) for k in mg.LAYERS])/255
        self.assertGreater(response(streaks[:3], 3, 8).min(), .35)
        self.assertGreater(response(streaks[3:], 3, 3).min(), .15)
        self.assertEqual(response(streaks[:1]*0, 7.04, 7.04).max(), 0)
        # A one-pixel quad can miss a pixel centre. Its taps must still be in range.
        self.assertTrue(np.isfinite(response(streaks, 1, 1)).all())

    def test_crossfades_keep_three_attacks_and_decay(self):
        tracks = np.zeros((2, sound.RATE*2))
        for i, ms in sound.CUTS[0]:
            tracks[i, sound.sample(ms):sound.sample(ms+4)] = .7
        x = sound.mix(tracks, sound.CUTS[0])
        self.assertEqual(len(x), sound.sample(820))
        np.testing.assert_allclose(sound.measure(x), [6, 76, 146], atol=.05)
        with self.assertRaises(ValueError):
            sound.measure(np.zeros_like(x))
        full = x.copy()
        full[sound.sample(10)] = 1.
        with self.assertRaisesRegex(ValueError, 'Clipped'):
            sound.measure(full)
        for index in (0, sound.sample(500)):
            y = x.copy()
            y[index:index+sound.sample(4)] = .95
            with self.assertRaises(ValueError):
                sound.measure(y)
        with self.assertRaises(ValueError):
            sound.mix(tracks[:, :100], sound.CUTS[0])

    def test_changed_source_never_writes_a_cut(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for layer in sound.LAYERS:
                path = root/layer/'single'
                path.mkdir(parents=True)
                for i in range(2):
                    (path/f'mg_{layer}_{i}.wav').write_bytes(b'wrong recording')
            with self.assertRaisesRegex(ValueError, 'inputs changed'):
                sound.run(root, root/'edits')
            self.assertFalse((root/'edits').exists())

    def test_second_cut_failure_discards_the_first_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'edits'
            samples = np.zeros(sound.sample(820))
            for mark in (6, 76, 146):
                samples[sound.sample(mark):sound.sample(mark+4)] = .5
            source = Path(tmp)/'src'
            for layer in sound.LAYERS:
                path = source/layer/'single'
                path.mkdir(parents=True)
                for i in range(2):
                    (path/f'mg_{layer}_{i}.wav').write_bytes(b'input')
            digest = sound.hashlib.sha256(sound.hashlib.sha256(b'input').digest()*8).hexdigest()
            read = sound.read
            with (patch.object(sound, 'INPUTS', digest),
                  patch.object(sound, 'read', side_effect=lambda b: samples if b == b'input' else read(b)),
                  patch.object(sound, 'mix', side_effect=[samples, ValueError('cut 2')]) as edits):
                with self.assertRaisesRegex(ValueError, 'cut 2'):
                    sound.run(source, out)
            self.assertEqual(edits.call_count, 2)
            self.assertEqual(list(Path(tmp).iterdir()), [source])


if __name__ == '__main__':
    unittest.main()
