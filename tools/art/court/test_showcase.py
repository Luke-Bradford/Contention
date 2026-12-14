"""Check the published catalogue and the boundary around generated copies."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from current_infantry import decode
from gallery import HERE
from showcase import write_site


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

    def test_incomplete_refresh_keeps_last_gallery(self):
        write_site([self.item],self.folder,['church'])
        before={p:p.read_bytes() for p in self.folder.rglob('*') if p.is_file()}
        for rows,ids in [([self.item],['missing']),([self.item,self.item],['church']),
                         ([(*self.item[:-1],'wrong')],['church'])]:
            with self.assertRaises(ValueError):write_site(rows,self.folder,ids)
            self.assertEqual(before,{p:p.read_bytes() for p in self.folder.rglob('*') if p.is_file()})
