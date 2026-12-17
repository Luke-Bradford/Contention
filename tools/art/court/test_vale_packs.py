"""Check the five-package recovery without Unreal or private soldier models."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import vale_packs as kit


class FieldPacks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.court = Path(temp.name).resolve()
        self.folder = self.court/'ValePacks'
        self.source = self.court/'Field/BrodekVale/Battle/Trial'
        self.build = self.court/'Field/March/Build'
        self.pins = kit.release()

    def fixture(self):
        for root, entries in ((self.source, kit.packages(self.pins)), (self.build, kit.exports(self.pins))):
            for name, _ in entries:
                path = root/name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(name.encode())
        self.pins['material'] = sha256(kit.MATERIAL.encode()).hexdigest()
        for name, row in self.pins['kits'].items():
            row['asset'] = sha256(('Content/Units/Kits/'+name+'.uasset').encode()).hexdigest()
            for i, lod in enumerate(row['lods']):
                filename = name+('_lod'+str(i) if i else '')+'.fbx'
                lod[1] = sha256(filename.encode()).hexdigest()

    def test_release(self):
        assets = [*kit.exports(self.pins), *kit.packages(self.pins)]
        self.assertEqual(len(assets), 17)
        self.assertEqual(len({digest for _, digest in assets}), 17)
        for _, digest in assets:
            self.assertRegex(digest, r'^[0-9a-f]{64}$')
        self.assertEqual({key: [n for n, _ in value['lods']] for key, value in self.pins['kits'].items()}, {
            'SM_adc_bedroll': [4168, 488, 214], 'SM_adc_drybag': [1892, 478, 272],
            'SM_edp_pannier': [2752, 732, 428], 'SM_edp_wrap': [1500, 272, 224]})

    def test_recover_only_kits(self):
        self.fixture()
        (self.source/'Content/Units/old_body.uasset').write_bytes(b'old')
        kit.recover(self.court, self.pins)
        self.assertEqual(len(list(self.folder.rglob('*.uasset'))), 5)
        self.assertFalse((self.folder/'Content/Units/old_body.uasset').exists())
        with self.assertRaises(FileExistsError):
            kit.recover(self.court, self.pins)
        extra = self.folder/'unrelated.uasset'
        extra.touch()
        with self.assertRaisesRegex(ValueError, 'only'):
            kit.verify(self.folder, self.pins)
        extra.unlink()
        (self.folder/kit.MATERIAL).write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'Changed'):
            kit.verify(self.folder, self.pins)

    def test_reject_before_write(self):
        self.fixture()
        for path in [self.build/'SM_edp_wrap_lod2.fbx', self.source/kit.MATERIAL,
                     self.source/'Content/Units/Kits/SM_adc_bedroll.uasset']:
            original = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed'):
                kit.recover(self.court, self.pins)
            self.assertFalse(self.folder.exists())
            path.write_bytes(original)
