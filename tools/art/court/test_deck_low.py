"""Regression checks for low deck fire, ground reach and grass coverage."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import numpy as np

import deck_low
from deck_verify import burn_checks
from wreck_burn import ground


class DeckEffects(unittest.TestCase):
    def test_low_flame_has_soft_margins_and_partial_coverage(self):
        x, y, z = np.ogrid[:132, :96, :52]
        fuel = np.exp(-((x-56.)**2/20+(y-48.)**2/50+(z-15.)**2/48)).astype('f')
        with patch.object(deck_low, 'load', return_value=(fuel*.15, fuel)):
            tile = deck_low.frame(None, 36)
        a = tile[:, :, 3]
        self.assertGreater(a.max(), 180)
        self.assertTrue((a[:61] == 0).all())
        self.assertFalse(a[-6:].any() or a[:, :6].any() or a[:, -6:].any())
        self.assertGreater(((a > 0) & (a < 96)).sum(), 250)

    def test_burn_shape_and_grass_mask(self):
        colour, mask = ground()
        burn_checks(colour, mask)
        with self.assertRaisesRegex(ValueError, 'Grass'):
            burn_checks(colour, np.roll(mask, 12, axis=0))
        colour[..., 2] //= 2
        with self.assertRaisesRegex(ValueError, 'ash'):
            burn_checks(colour, mask)

    def test_loop_metadata_and_pins(self):
        here = Path(__file__).resolve().parent
        deck = json.loads((here/'wreck_deck.json').read_bytes())['deck']
        main, low = deck['effects']
        base = json.loads((here/'wreck_fire.json').read_bytes())
        self.assertEqual(main, base['effects'][0])
        self.assertEqual(deck['sha256'][main['texture']], base['sha256'][main['texture']])
        self.assertEqual(low, dict(main, name='wreck_low', texture='wreck_low.png', duration_s=1.925))
        self.assertEqual(set(deck['sha256']), {main['texture'], low['texture']})
