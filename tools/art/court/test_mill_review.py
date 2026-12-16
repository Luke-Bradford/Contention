"""Check the local review links without distributing any photo or game content."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mill_review import SHOTS, build, view_data


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.folder = base/'MillLane'
        self.battle = base/'915'
        self.refs = base/'photo refs'
        for d in (self.folder, self.battle, self.refs, base/'matched/buildings', base/'buildings-full'):
            d.mkdir(parents=True)
        self.credits = []
        for key, _, shot, photo, _ in SHOTS:
            file = shot+'.png'
            (self.folder/file).write_bytes(b'new')
            if key == 'mill_house':
                (base/'buildings-full'/file).write_bytes(b'gable')
            else:
                (base/'matched/buildings'/file).write_bytes(b'old')
                (self.battle/file).write_bytes(b'battle')
            (self.refs/photo).write_bytes(b'ref')
            self.credits.append(dict(id=photo, author='"><script>bad()</script>', photo=photo,
                                     license='CC0', license_url='https://example.org/rights',
                                     source='https://example.org/pic'))
        self.args = self.folder, self.battle, self.refs
        self.page = self.folder/'index.html'
        self.save_credits()

    def save_credits(self):
        (self.refs/'credits.json').write_text(json.dumps(self.credits), encoding='utf8')

    def test_paired_views(self):
        data = view_data(*self.args)
        self.assertIsNone(data['mill_house']['battle'])
        for key, _, shot, _, _ in SHOTS[:2]:
            self.assertEqual(data[key]['battle'], (self.battle/(shot+'.png')).as_uri())
            self.assertIn('photo%20refs', data[key]['photo'])
        build(*self.args)
        page = self.page.read_text(encoding='utf8')
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>bad()', page)
        self.assertNotIn('MILL_DATA', page)

    def test_terrain_replaces_previous_camera_set(self):
        out = self.folder.parent/'MillTerrain'
        out.mkdir()
        for _, _, shot, _, _ in SHOTS:
            (out/(shot+'.png')).write_bytes(b'new grade')
        with self.assertRaisesRegex(ValueError, 'separate folder'):
            build(*self.args, terrain=True)
        build(out, self.battle, self.refs, terrain=True)
        page = (out/'index.html').read_text(encoding='utf8')
        self.assertIn('#933 capture', page)
        self.assertIn('value="0"', page)
        self.assertNotIn('matched/buildings', page)
        for _, _, shot, _, _ in SHOTS:
            self.assertIn((self.folder/(shot+'.png')).as_uri(), page)
        (self.folder/'plots-40.png').unlink()
        with self.assertRaises(FileNotFoundError):
            build(out, self.battle, self.refs, terrain=True)
        self.assertEqual((out/'index.html').read_text(encoding='utf8'), page)

    def test_autumn_selects_latest_battle_and_only_its_own_overlay(self):
        prior = self.folder.parent/'MillTerrain'
        battle = self.folder.parent/'934/after'
        prior.mkdir()
        battle.mkdir(parents=True)
        for key, _, shot, _, _ in SHOTS:
            (prior/(shot+'.png')).write_bytes(b'prior')
            if key != 'mill_house':
                (battle/(shot+'.png')).write_bytes(b'battle')
        with patch('mill_layers.inspect_data', return_value={'views': {}, 'label': 'MILL_DATA kept'}) as inspect:
            build(self.folder, battle, self.refs, autumn=True)
            inspect.assert_called_once_with(self.folder, SHOTS)
        page = self.page.read_text(encoding='utf8')
        self.assertIn('#934 capture', page)
        self.assertIn('MillTerrain/plots-40.png', page)
        self.assertIn('Mill Lane · Late autumn', page)
        self.assertNotIn('GAME_DATA', page)
        self.assertIn('MILL_DATA kept', page)
        self.assertNotIn('matched/buildings', page)
        with self.assertRaises(FileNotFoundError):
            build(self.folder, battle, self.refs, autumn=True)
        self.assertEqual(self.page.read_text(encoding='utf8'), page)

    def test_parish_links_both_night_states_only_for_village_views(self):
        previous = self.folder.parent/'MillAutumn'
        previous.mkdir()
        for key, _, stem, _, _ in SHOTS:
            (previous/(stem+'.png')).write_bytes(b'previous')
            if key!='mill_house':
                for suffix in ('-dark', '-lit'):
                    (self.folder/(stem+suffix+'.png')).write_bytes(b'night')
        views = view_data(*self.args, parish=True)
        self.assertNotIn('lit', views['mill_house'])
        self.assertNotIn('dark', views['mill_house'])
        for key, _, stem, _, _ in SHOTS[:2]:
            self.assertIn('MillAutumn/', views[key]['previous'])
            for state in ('lit','dark'):
                self.assertTrue(views[key][state].endswith(stem+'-'+state+'.png'))
        (self.folder/(SHOTS[0][2]+'-dark.png')).unlink()
        with self.assertRaises(FileNotFoundError):
            view_data(*self.args, parish=True)

    def test_tokens_in_picture_metadata_are_literal(self):
        marker = 'MILL_DATA MILL_TITLE GAME_DATA BATTLE_ID'
        self.credits[0]['author'] = marker
        self.save_credits()
        build(*self.args)
        self.assertIn(marker, self.page.read_text(encoding='utf8'))

    def test_incomplete_refresh(self):
        build(*self.args)
        previous = self.page.read_bytes()
        (self.folder/'plots-40.png').write_bytes(b'')
        with self.assertRaises(FileNotFoundError):
            build(*self.args)
        self.assertEqual(self.page.read_bytes(), previous)

    def test_failed_replace_cleans_up(self):
        build(*self.args)
        previous = self.page.read_bytes()
        with patch.object(Path, 'replace', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                build(*self.args)
        self.assertEqual(self.page.read_bytes(), previous)
        self.assertFalse(list(self.folder.glob('.review-*')))

    def test_invalid_credit(self):
        for field, value in [('source', 'javascript:bad()'), ('photo', '../MillLane/plots-40.png'),
                             ('author', None), ('license', ' ')]:
            with self.subTest(field=field), patch.dict(self.credits[0], {field: value}):
                self.save_credits()
                with self.assertRaises(ValueError):
                    build(*self.args)
                self.assertFalse(self.page.exists())
