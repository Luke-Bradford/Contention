"""Geometry and handoff contracts without Blender or private source files."""
import json
import unittest
import numpy as np
from combat_damage import Batch, DEBRIS, HERE, SIZES, crater, section
from combat_package import roster


class Damage(unittest.TestCase):
    def test_fractures_fit_the_grid(self):
        data = json.loads((HERE.parents[2]/'data/constructions.json').read_bytes())
        for family, states in [('walls', ('holed','breached','collapse')),
                               ('roofs', ('holed','open','collapse'))]:
            roof = family=='roofs'
            for i,(key,spec) in enumerate(data[family].items()):
                for j,state in enumerate(states):
                    with self.subTest(key=key,state=state):
                        v,f,c = section(key,spec,state,i*41+j+911,roof).arrays()
                        self.assertTrue(np.isfinite(v).all() and np.isfinite(c).all())
                        self.assertTrue(len(f)>0 and 0<=f.min()<=f.max()<len(v))
                        cell = roof or state=='collapse'
                        plane = v[:,[0,1 if cell else 2]]
                        lo,hi = plane.min(0),plane.max(0)
                        if state=='collapse':
                            self.assertGreaterEqual(lo.min(),-.08)
                            self.assertLessEqual(hi.max(),2.08)
                            self.assertLess(v[:,2].max(),.6)
                        else:
                            np.testing.assert_allclose(lo,[0,0],atol=.06)
                            height = 1.2 if key=='timber_pickets' else 2 if roof else 3.5
                            np.testing.assert_allclose(hi,[2,height],atol=.06)
                        if state=='breached':
                            sill = plane[plane[:,1]<.1,0]
                            self.assertLess(sill.min(),.1)
                            self.assertGreater(sill.max(),1.9)
                            self.assertFalse(np.any((sill>.8)&(sill<1.2)))

    def test_rims_basins_and_spoil(self):
        for i,d in enumerate(SIZES.values()):
            v,_,_ = crater(i,d).arrays()
            r = np.linalg.norm(v[:,:2],axis=1)/d
            self.assertLess(v[r<.15,2].min(),-.1*d)
            self.assertGreater(v[(r>.39)&(r<.6),2].max(),.06*d)
            self.assertGreater(r.max(),.85)
            self.assertLess(r.max(),1.)

    def test_fragment_budget(self):
        for k,(colour,size) in DEBRIS.items():
            mesh = Batch(42)
            mesh.chip((0,0,0),size,colour,kind=k)
            v,f,_ = mesh.arrays()
            self.assertLessEqual(len(f),24)
            self.assertTrue((np.ptp(v,axis=0)>0).all())

    def test_missing_detached_part_or_anchor_refused(self):
        bounds = [[-1,-1,0],[1,1,1]]
        rows = {str(i):dict(unit=str(i),state='burnt',bounds=bounds,
                            attach_m=dict(fire=[0,0,.5],smoke=[0,0,1],
                                          hatches=[[.4,0,1],[-.3,0,1]])) for i in range(52)}
        index = {k:dict(burnt=k) for k in rows}
        self.assertEqual(roster(rows,index),set(rows))
        index['0']['turret_off']='piece'
        with self.assertRaises(ValueError):
            roster(rows,index)
        del index['0']['turret_off']
        for sites in ([], [[0,0,1]], [[0,0,1]]*2, [[0,0,1],[2,0,1]],
                      [[0,0,1],[0,0]], [[0,0,1],[0,0,float('nan')]],
                      [[i/5,0,1] for i in range(5)]):
            rows['0']['attach_m']['hatches']=sites
            with self.assertRaises(ValueError):
                roster(rows,index)
        rows['0']['attach_m']['hatches']=[[0,0,1],[.45,0,1]]
        rows['0']['attach_m']['smoke'][2]=2
        with self.assertRaises(ValueError):
            roster(rows,index)


if __name__=='__main__':
    unittest.main()
