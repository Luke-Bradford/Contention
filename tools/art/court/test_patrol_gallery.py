import unittest

from patrol_gallery import install, PLATES, ROAD, TROOPS, validate


class Patrol(unittest.TestCase):
    def setUp(self):
        self.soldiers = dict(name=TROOPS, views=PLATES.copy())
        self.drive = dict(name=ROAD,clips={'ADC':'a','EDP':'b'})
        self.existing = [dict(name=name) for name in
                         ('Infantry targets','Moving infantry','Starting and stopping','Three transports')]
        self.doc = {'review':{'units':self.existing.copy()}}

    def test_publish_twice(self):
        for _ in range(2):
            install(self.doc,(self.soldiers,self.drive))
        self.assertEqual(self.doc['review']['units'],
                         [*self.existing[:2],self.soldiers,self.drive,*self.existing[2:]])

    def test_missing_view(self):
        del self.soldiers['views']['Export']
        with self.assertRaises(ValueError):
            install(self.doc,(self.soldiers,self.drive))
        self.assertEqual(self.doc['review']['units'],self.existing)

    def test_partial_clip(self):
        del self.drive['clips']['EDP']
        with self.assertRaises(ValueError):
            install(self.doc,(self.soldiers,self.drive))

    def test_bad_import(self):
        stats = {t:dict(bones=15,triangles=24000,height=1.86) for t in ('adc','edp')}
        validate(stats)
        stats['adc']['bones'] = 0
        with self.assertRaises(ValueError):
            validate(stats)
        with self.assertRaises(ValueError):
            validate({'edp':stats['edp']})


if __name__=='__main__':
    unittest.main()
