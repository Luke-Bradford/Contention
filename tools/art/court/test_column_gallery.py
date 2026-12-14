import unittest

from column_gallery import check,install,VIEWS,TRUCKS,SQUADS,FLEET,TEAMS


class Column(unittest.TestCase):
    def setUp(self):
        self.poses = {t:dict(transport=28200,section=dict(figures=[
            dict(index=i,sole_mm=0,max_extension_mm=29) for i in range(3)])) for t in TEAMS}
        self.motion = {t:dict(frames=144,gap_mm=.1,arch_mm=40,down=-2,up=2) for t in TEAMS}
        self.items = (dict(name=SQUADS,views=VIEWS.copy()),
                      dict(name=FLEET,views=TRUCKS.copy(),clips={'ADC':'a','EDP':'b'}))

    def test_import(self):
        check(self.poses,self.motion)
        self.poses['edp']['section']['figures'][1]['max_extension_mm']=450
        with self.assertRaises(ValueError):
            check(self.poses,self.motion)

    def test_partial_set(self):
        self.poses['adc']['section']['figures'].pop()
        with self.assertRaises(ValueError):
            check(self.poses,self.motion)

    def test_contact(self):
        for key,bad in [('gap_mm',5),('arch_mm',0),('down',0),('frames',143),('up',float('nan'))]:
            ride = self.motion['adc']
            old,ride[key] = ride[key],bad
            with self.assertRaises(ValueError):
                check(self.poses,self.motion)
            ride[key] = old

    def test_update(self):
        rows = [dict(name=k) for k in ('Infantry targets','Field uniforms','Roadside arrival','Starting and stopping')]
        doc = {'review':{'units':rows}}
        for _ in range(2):
            install(doc,self.items)
        self.assertEqual([r['name'] for r in rows],
                         ['Infantry targets',SQUADS,'Field uniforms',FLEET,'Roadside arrival','Starting and stopping'])

    def test_missing_view(self):
        self.items[1]['views'].pop('EDP rear')
        with self.assertRaises(ValueError):
            install({'review':{'units':[]}},self.items)


if __name__=='__main__':
    unittest.main()
