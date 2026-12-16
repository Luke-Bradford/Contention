"""Check the published catalogue and the boundary around generated copies."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
from gallery import HERE, decode, publish
from showcase import DETAILS, MILL_STUDIES, PLACES, details, rebuild, vale_selection, write_site


class Showcase(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.folder=self.root/'Art'
        self.media=self.folder/'media'
        self.media.mkdir(parents=True)
        self.file=self.root/'church.png'
        Image.new('RGB',(20,10),'olive').save(self.file)
        self.item=('Places','church','Church','Vale','',self.file,sha256(self.file.read_bytes()).hexdigest())

    def test_only_selected_images_survive(self):
        stale=self.media/('a'*24+'.png')
        clip=self.media/('b'*24+'.mp4')
        other=self.media/'my-photo.png'
        for file in (stale,clip,other):file.write_bytes(b'local')
        write_site([self.item],self.folder,['church'])
        self.assertFalse(stale.exists())
        self.assertFalse(clip.exists())
        self.assertTrue(other.exists())
        self.assertTrue(self.file.is_file())
        manifest=(self.folder/'latest.js').read_bytes()
        doc=decode(manifest,(HERE/'gallery.html').read_bytes())
        self.assertEqual(set(doc),{'items','featured'})
        self.assertEqual([item['id'] for item in doc['items']],['church'])
        self.assertEqual((self.folder/doc['items'][0]['src']).read_bytes(),self.file.read_bytes())
        write_site([self.item],self.folder,['church'])
        self.assertEqual(manifest,(self.folder/'latest.js').read_bytes())

    def test_only_current_vale_release(self):
        root=self.root/'Organic'
        root.mkdir()
        (root/'index.html').touch()
        (root/'matched/buildings').mkdir(parents=True)
        (root/'matched/buildings/vale_01_village_40.png').touch()
        self.assertEqual(list(vale_selection(self.root)),[])
        self.assertFalse(any(row[2]=='Brodek Vale' for row in PLACES))
        effects=self.root/'Combat/Followup'
        effects.mkdir(parents=True)
        (effects/'index.html').touch()
        old_media=set()
        for version,release in enumerate(('MillLane','MillTerrain','MillAutumn','MillParish')):
            folder=root/release
            folder.mkdir()
            for i,(_,_,image) in enumerate(MILL_STUDIES):
                Image.new('RGB',(20,10),(60,130+version,i)).save(folder/(image+'.png'))
            self.assertFalse(any(row[5].parent==folder for row in vale_selection(self.root)))
            (folder/'index.html').touch()
            if release=='MillParish':
                with self.assertRaises(FileNotFoundError):
                    list(vale_selection(self.root))
                for key,_,image in MILL_STUDIES:
                    if key!='mill_house':
                        for state in ('-lit','-dark'):
                            picture=folder/(image+state+'.png')
                            picture.touch()
                            with self.assertRaises(FileNotFoundError) as error:
                                list(vale_selection(self.root))
                            self.assertEqual(error.exception.args[0],picture)
                            Image.new('RGB',(20,10)).save(picture)
            rows=list(vale_selection(self.root))
            self.assertEqual([r[1] for r in rows],['mill_lane','mill_aerial','mill_house'])
            self.assertEqual({row[5].parent for row in rows},{folder})
            self.assertEqual(all('Churchyard' in row[3] for row in rows),release=='MillParish')
            self.assertEqual(all('Late autumn' in row[3] for row in rows),release=='MillAutumn')
            with patch('gallery.SITE',self.folder), patch('showcase.SITE',self.folder), \
                    patch('showcase.COURT',self.root), patch('showcase.FEATURED',['church']), \
                    patch('showcase.selection',return_value=rows+[self.item]):
                rebuild()
                with self.assertRaises(ValueError):
                    publish({'items':[], 'featured':[], 'unrelated':True},self.folder)
            data=decode((self.folder/'latest.js').read_bytes(),(HERE/'gallery.html').read_bytes())
            self.assertEqual(data['featured'],['mill_lane','mill_aerial','mill_house','church'])
            self.assertEqual(data['reviews'],[release,'effects'])
            self.assertEqual([item['id'] for item in data['items'] if item.get('night')],
                             ['mill_lane','mill_aerial'] if release=='MillParish' else [])
            self.assertTrue(old_media.isdisjoint(self.media.iterdir()))
            old_media={self.folder/item['src'] for item in data['items'] if item['id']!='church'}
        self.assertTrue((root/'MillLane/plots-40.png').exists())
        rows[1][5].unlink()
        with self.assertRaises(FileNotFoundError):
            list(vale_selection(self.root))

    def test_current_details_and_kills(self):
        self.assertEqual(list(details(self.root)), [])
        folder = self.root/'Organic/Copse'
        (folder/'preview').mkdir(parents=True)
        manifest = folder/'copse.json'
        manifest.write_bytes(b'{}')
        with self.assertRaises(ValueError):
            list(details(self.root))
        pins = {'copse.json': sha256(manifest.read_bytes()).hexdigest()}
        for i,(stem,_) in enumerate(DETAILS['Copse']):
            file = 'preview/'+stem+'.png'
            Image.new('RGB', (16,10), (58,80+i,44)).save(folder/file)
            pins[file] = sha256((folder/file).read_bytes()).hexdigest()
        with patch('showcase.read',return_value={'Copse':pins}):
            rows = list(details(self.root))
        self.assertEqual(len(rows), 3)
        for missing in ['copse.json', 'preview/east-150.png']:
            subset = {k:v for k,v in pins.items() if k != missing}
            with patch('showcase.read',return_value={'Copse':subset}), \
                    self.assertRaisesRegex(ValueError, 'Missing Vale file or digest'):
                list(details(self.root))
        kills = self.root/'Combat/Kills'
        kills.mkdir(parents=True)
        (kills/'index.html').touch()
        with patch('gallery.SITE',self.folder), patch('showcase.SITE',self.folder), \
                patch('showcase.COURT',self.root), patch('showcase.FEATURED',[]), \
                patch('showcase.selection',return_value=rows+[
                    ('Places', 'vale_unrelated', *self.item[2:])]):
            rebuild()
            data=decode((self.folder/'latest.js').read_bytes(),(HERE/'gallery.html').read_bytes())
            self.assertEqual(data['featured'], ['vale_east_150','vale_row_40','vale_wood_150'])
            self.assertEqual(data['reviews'], ['kills'])
            rows[0][5].write_bytes(self.file.read_bytes())
            with self.assertRaises(ValueError):
                rebuild()
        with patch('showcase.read',return_value={'Copse':pins}):
            with self.assertRaisesRegex(ValueError, 'Changed Vale file'):
                list(details(self.root))
            rows[0][5].unlink()
            with self.assertRaisesRegex(ValueError, 'Missing Vale file or digest'):
                list(details(self.root))

    def test_unknown_or_mixed_release(self):
        for releases in [('Other',)*3, ('MillLane','MillTerrain','MillTerrain')]:
            rows=[('Places',key,title,'Vale','',self.root/release/(image+'.png'),None)
                  for (key,title,image),release in zip(MILL_STUDIES,releases)]
            with patch('showcase.selection',return_value=rows), patch('showcase.write_site') as save:
                with self.assertRaisesRegex(ValueError,'Incomplete or mixed'):
                    rebuild()
                save.assert_not_called()

    def test_incomplete_refresh_keeps_last_gallery(self):
        write_site([self.item],self.folder,['church'])
        before={p:p.read_bytes() for p in self.folder.rglob('*') if p.is_file()}
        for rows,ids in [([self.item],['missing']),([self.item,self.item],['church']),
                         ([(*self.item[:-1],'wrong')],['church'])]:
            with self.assertRaises(ValueError):write_site(rows,self.folder,ids)
            self.assertEqual(before,{p:p.read_bytes() for p in self.folder.rglob('*') if p.is_file()})
