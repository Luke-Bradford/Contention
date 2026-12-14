"""Bind space, topology and comparison contracts for the two revised uniforms."""
import unittest
import numpy as np
from collections import Counter
from seam_cloth import cowl,pockets,tuck
from seam_project import TEAMS
from seam_check import GROUP,DETAIL,VIEWS,FITTING


class FitTest(unittest.TestCase):
    def test_tuck(self):
        for z in (1459,1507):
            self.assertEqual(tuck(0,-37,z,z),(0,-37,z))
            self.assertEqual(tuck(160,30,z,z),(160,30,z))
            self.assertEqual(tuck(-10,77,z-120,z),(-10,77,z-120))
            self.assertLess(tuck(0,79,z-14,z)[1],49)

    def test_band(self):
        for team in TEAMS:
            for l in (0,1):
                points,rings,n=cowl(team,l,1500)
                self.assertEqual(len(points),rings*n)
                for p,w,dye,j in points:
                    self.assertTrue(.1<w<.96 and dye>0.)
                shape=np.array([p for p,*_ in points]).reshape(rings,n,3)
                self.assertTrue(np.all(np.linalg.norm(shape-np.roll(shape,1,axis=1),axis=2)>1))
                self.assertTrue(np.all(np.linalg.norm(shape-np.roll(shape,1,axis=0),axis=2)>.01))
                self.assertGreater(shape[:,n//4,2].max(),shape[:,3*n//4,2].max()+35)

    def test_pocket_shells(self):
        for team in TEAMS:
            for l in (0,1):
                p=pockets(team,l)
                self.assertTrue(set(p.bones)=={"pelvis"})
                counts=Counter((i,j) for tri,_,_ in p.faces for i,j in zip(tri,tri[1:]+tri[:1]))
                self.assertTrue(all(n==1 and counts[j,i]==1 for (i,j),n in counts.items()))
                self.assertIn("flap",p.labels)
                self.assertEqual("tab" in p.labels,not l)
                self.assertTrue(np.isfinite(p.points).all())

    def test_views(self):
        self.assertEqual(set(VIEWS),set(GROUP.values())|set(DETAIL.values())|set(FITTING.values())|{"returnView"})
        self.assertNotIn("front",VIEWS)
        self.assertEqual(VIEWS["both"],VIEWS["returnView"])
        for k in ("frontA","frontE"):
            self.assertLess(float(VIEWS[k].split()[0]),522)
        self.assertFalse(set(FITTING.values())&set(DETAIL.values()))
