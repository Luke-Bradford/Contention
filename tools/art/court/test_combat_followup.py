import unittest
import json
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
from combat_followup import CUES, SMOKE, LOOPS, frame
from combat_followup import export, player, publish


class Effects(unittest.TestCase):
    def test_publish_and_player(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tile = np.zeros((256, 256, 4), 'uint8')
            with patch.dict(CUES, {'oil_column': CUES['oil_column']}, clear=True), \
                    patch('combat_followup.frame', return_value={'': tile, '_rlt': tile, '_bbf': tile}):
                export(root)
            rec = json.loads((root/'followup.json').read_text(encoding='utf-8'))
            cue, = rec['effects']
            self.assertEqual(cue['data_linear'], ['oil_column_rlt.png', 'oil_column_bbf.png'])
            self.assertTrue(cue['loop'])
            self.assertEqual(cue['pivot_uv'], [.5, .9609375])
            for name in [cue['texture'], *cue['data_linear']]:
                path = root/'Textures'/name
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), rec['sha256'][name])
            self.assertIn('oil_column', (root/'index.html').read_text(encoding='utf-8'))
            with self.assertRaises(OSError):
                def broken(temp):
                    temp.write_bytes(b'bad')
                    raise OSError()
                publish(root/'followup.json', broken)
            self.assertFalse((root/'followup.tmp').exists())
            self.assertEqual(json.loads((root/'followup.json').read_text(encoding='utf-8')), rec)
        html = player()
        self.assertNotIn('Import/Textures/', html)
        for name in CUES:
            self.assertIn(name, html)
        with patch.object(Path, 'read_text', return_value='broken'):
            with self.assertRaisesRegex(ValueError, 'combat_preview.html'):
                player()

    def test_clips_and_borders(self):
        self.assertEqual(set(CUES), {'flash_rifle', 'flash_mg', 'flash_tank', 'puff_dirt',
                         'puff_dust', 'puff_wood', 'puff_metal', 'puff_brick', 'collapse_dust', 'building_fire',
                         'building_smoke', 'oil_column', 'cookoff_jet'})
        for name in CUES:
            layers = frame(name, 24)
            self.assertEqual(set(layers), {'', '_rlt', '_bbf'} if name in SMOKE else {''})
            a = layers[''][..., 3]
            self.assertGreater(a.max(), 64)
            self.assertFalse(a[[0, -1], :].any() or a[:, [0, -1]].any())
            for layer in layers.values():
                self.assertEqual(layer.shape, (256, 256, 4))
                np.testing.assert_array_equal(layer[..., 3], a)
            if name not in LOOPS:
                self.assertFalse(frame(name, 63)[''][..., 3].any())

    def test_puff_framing(self):
        for name in CUES:
            if name.startswith('puff_'):
                for i in (5, 24, 37, 49, 56):
                    a = frame(name, i)[''][..., 3]
                    self.assertFalse(a[:8].any() or a[-8:].any() or a[:, :8].any()
                                     or a[:, -8:].any(), (name, i))
        def brightness(name):
            tile = frame(name, 24)['']
            return tile[tile[..., 3] > 64, :3].mean()
        self.assertGreater(brightness('puff_dust'), brightness('puff_dirt')*1.25)

    def test_flame_core(self):
        for i in range(16, 26):
            self.assertGreater(frame('building_fire', i)[''][185:225, 104:152, 3].min(), 32, i)

    def test_seam(self):
        for name in LOOPS:
            last, first, second = [frame(name, n)[''][..., 3].astype(float) for n in (63, 0, 1)]
            self.assertLess(np.mean(abs(last-first)), 2*np.mean(abs(second-first)))
            self.assertTrue(first.any())
