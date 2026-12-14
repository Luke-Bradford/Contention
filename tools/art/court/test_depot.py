import unittest
from collections import Counter
from depot_data import catalogue,battle,FOOT,CARS,TEAMS
from depot_gallery import pictures,files
from depot_zoom import config,framing,GROUPS


class RosterTests(unittest.TestCase):
    def test_camera(self):
        bands,start,fov=config()
        self.assertEqual((bands[0],start,fov),((12.,28.),90.,50.))
        for h,px in ((12,132.38),(40,47.05),(90,20.52)):
            self.assertAlmostEqual(framing(h,bands,fov)[2],px,delta=.01)
        self.assertAlmostEqual(framing(12,bands,fov,3840)[2],264.77,delta=.01)
        with self.assertRaises(ValueError):framing(11,bands,fov)
        self.assertCountEqual([key for key,x in GROUPS],[r['id'] for r in battle() if r['role'] in ('mg','mortar')])

    def test_counts(self):
        rows=[r for f in catalogue().values() for r in f['rows']]
        self.assertEqual(len(rows),102)
        self.assertEqual(Counter(r['category'] for r in rows),
                         {'Infantry':44,'Vehicles':52,'UAVs':6})

    def test_battle(self):
        rows=battle()
        self.assertEqual(len(rows),20)
        self.assertEqual(sum(r['count'] for r in rows),28)
        for f in TEAMS:
            squad=[r for r in rows if r['id'].startswith(f+'_')]
            self.assertCountEqual([r['role'] for r in squad],FOOT+CARS)
            for r in squad:
                if r['role'] in ('mg','mortar'):
                    self.assertEqual(r['size'],3 if r['role']=='mg' else 4)
                    self.assertTrue(r['kit'])

    def test_scu_mounted_recon(self):
        raid=next(r for r in catalogue()['scu']['rows'] if r['role']=='recon')
        self.assertEqual(raid['category'],'Vehicles')
        self.assertEqual(raid['count'],0)

    def test_options(self):
        names=list(files())
        self.assertEqual(len(names),len(set(names)))
        self.assertEqual(sum(n.endswith('.blend') for n in names),22)
        for r in battle():
            self.assertEqual(len(pictures(r)),4 if r['role'] in CARS else 1)
            for k in pictures(r):self.assertIn(k+'.png',names)
