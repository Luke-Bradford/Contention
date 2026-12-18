"""The independent binding specification for the public spill kit."""
import json
from pathlib import Path
import unittest

from spill_shader import ATLAS, NAME, SLOTS


class SpillBinding(unittest.TestCase):
    def test_pinned_delivery(self):
        root = Path(__file__).parent
        doc = json.loads((root/'spill_release.json').read_bytes())
        self.assertEqual(doc['path'], 'Saved/Court/Spill907')
        files = ['Bake/T_Spill.png']
        for package in ('M_Spill', 'M_'+NAME, 'T_Spill'):
            files.append(f'Install/Content/Bench/Court/Spill/{package}.uasset')
        self.assertEqual(set(doc['sha256']), set(files))
        for digest in doc['sha256'].values():
            self.assertRegex(digest, r'^[a-f0-9]{64}\Z')
        for release, package in (('rim', 'Rim/SM_Rim'), ('hull_fire', 'HullFire/V_HullFire')):
            pins = json.loads((root/(release+'_release.json')).read_bytes())['sha256']
            self.assertIn(f'Install/Content/Bench/Court/{package}.uasset', pins)

    def test_binding_order(self):
        self.assertEqual(ATLAS, 'SpillAtlas')
        self.assertEqual(SLOTS, ('CellId', 'SpanCm', 'AgeS', 'Heat', 'Scorch', 'Cycle', 'LeanX', 'LeanY', 'Phase'))
