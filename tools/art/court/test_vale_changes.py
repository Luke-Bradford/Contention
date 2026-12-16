"""Check the minimal change-view contract with disposable frames."""
from hashlib import sha256
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from vale_changes import VIEWS, comparisons, current_views


class Changes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root/'Organic/ReviewPairs'
        self.index = self.folder/'views.json'
        self.pin = self.root/'release.json'
        pinned = patch('vale_changes.RELEASE', self.pin)
        pinned.start()
        self.addCleanup(pinned.stop)

    def fixture(self):
        doc = dict(views={}, sources={})
        for name in ('Farmsteads', 'Copse'):
            folder = self.folder.parent/name
            folder.mkdir(parents=True)
            (folder/(name.lower()+'.json')).write_bytes(b'{}')
            doc['sources'][name] = sha256(b'{}').hexdigest()
        for phase in ('before', 'after'):
            dest = self.folder/phase
            dest.mkdir(parents=True)
            for i,(key, (_,height,_)) in enumerate(VIEWS.items()):
                entry = doc['views'].setdefault(key, dict(height=height))
                frame = entry[phase] = {}
                colour = (i*70, 35 if phase == 'before' else 150, 22)
                for ext in ('png','webp'):
                    path = dest/f'{key}-{height}.{ext}'
                    Image.new('RGB',(1920,1080),colour).save(path)
                    frame[ext] = sha256(path.read_bytes()).hexdigest()
        self.index.write_text(json.dumps(doc))
        self.pin.write_bytes(self.index.read_bytes())

    def test_light_preview_and_full_source(self):
        self.assertEqual(comparisons(self.root), [])
        self.fixture()
        changes = comparisons(self.root)
        self.assertEqual([r['key'] for r in changes], ['cottage','barn','east'])
        self.assertIn('after/cottage-40.webp?v=',changes[0]['after']['webp'])
        self.assertIn('before/east-150.png?v=',changes[-1]['before']['png'])
        old = [('Places', 'vale_barn_40', 'Barn', '', '', None, None)]
        row, = current_views(self.root, old, changes)
        self.assertEqual(row[5],self.folder/'after/barn-40.png')
        self.assertEqual(sha256(row[5].read_bytes()).hexdigest(),row[6])
        (self.folder/'before/barn-40.webp').write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'Stale comparison'):
            comparisons(self.root)

    def test_battle_precedes_studies_and_checks_release(self):
        self.fixture()
        battle = self.folder.parent/'BattlePairs'
        shutil.copytree(self.folder, battle)
        pin = self.root/'battle.json'
        views = json.loads(self.index.read_bytes())['views']
        doc = {'views': {'village': dict(views['barn'], name='barn-40'),
                         'valley': dict(views['east'], name='east-150')}}
        pin.write_text(json.dumps(doc))
        with patch('vale_changes.BATTLE_RELEASE', pin):
            with self.assertRaisesRegex(ValueError, 'Unverified battle'):
                comparisons(self.root)
            (battle/'views.json').write_bytes(pin.read_bytes())
            self.assertEqual([r['source'] for r in comparisons(self.root)],
                             ['Unreal']*2+['Blender']*3)
            (battle/'views.json').write_bytes(b'{')
            with self.assertRaisesRegex(ValueError, 'Malformed battle'):
                comparisons(self.root)
            (battle/'views.json').write_bytes(pin.read_bytes())
            self.index.unlink()
            self.assertEqual([r['key'] for r in comparisons(self.root)], ['village', 'valley'])

    def test_reject_mixed_inputs(self):
        self.fixture()
        self.index.write_bytes(b'{')
        with self.assertRaisesRegex(ValueError, 'Malformed study'):
            comparisons(self.root)
        self.index.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'Unverified'):
            comparisons(self.root)
        self.index.write_bytes(self.pin.read_bytes())
        (self.folder.parent/'Copse/copse.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'copse.json'):
            comparisons(self.root)
