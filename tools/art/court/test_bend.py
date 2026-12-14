"""Knee profiles, stable ankle blend, contact and matched view contracts."""
from collections import Counter
from copy import deepcopy
import unittest
import numpy as np
from bend_pad import build,TAGS
from bend_boot import build as boot,original
from bend_check import KNEES,VANTAGE,CLIPS,panels,FITTING,SELECTED
from march_cast import cast,assign,ROSTER


class BendTests(unittest.TestCase):
    def test_closed_and_outward(self):
        for t in ("adc","edp"):
            for side in (-1,1):
                for level in range(3):
                    m=build(t,side,level)
                    f=[i for i,_,_ in m.faces]
                    self.assertEqual(len(f),(288,72,36)[level])
                    edges=Counter((a,b) for v in f for a,b in zip(v,v[1:]+v[:1]))
                    self.assertTrue(all(n==1 and edges[b,a]==1 for (a,b),n in edges.items()))
                    p=np.array(m.points)
                    self.assertEqual(len(p)-len(edges)//2+len(f),2)
                    self.assertTrue((side*p[:,0]>78.).all())
                    a,b,c=p[f].transpose(1,0,2)
                    self.assertGreater(np.einsum("ij,ij->",a,np.cross(b,c))/6,240000)
                    self.assertGreater(np.linalg.norm(np.cross(b-a,c-a),axis=1).min(),.01)
                    self.assertEqual(m.triangles,Counter(m.materials))
                    w=np.array(m.influences)
                    self.assertTrue((w>0).all())
                    np.testing.assert_allclose(w.sum(1),1.)

    def test_separate_finishes(self):
        for j,v in enumerate(TAGS.values()):
            for g in (float(np.float16(1.-v)),1.-float(np.float16(v))):
                self.assertTrue(.805<g<.83)
                self.assertEqual(int((.829-g)*250+.5),j)
        for v in (.16,.201,.211,.214):
            self.assertFalse(.805<1.-v<.83)

    def test_ankle(self):
        for t in ("adc","edp"):
            for s in (1,-1):
                for i in range(3):
                    a=original(t,s,i)
                    b=boot(t,s,i)
                    self.assertEqual(a.faces,b.faces)
                    self.assertEqual(a.points,b.points)
                    old=np.array(a.influences)
                    w=np.array(b.influences)
                    np.testing.assert_allclose(w.sum(1),1.)
                    np.testing.assert_array_equal(old[:,1],w[:,1])
                    self.assertGreaterEqual(w.min(),0)
                    under=np.array(a.points)[:,2]<32.
                    self.assertTrue((w[under,2]==0.).all())
                    self.assertGreater(np.abs(w-old).max(),.1)

    def test_pad_contact(self):
        data={s:{k:dict(frames=n,open=[],through=[]) for k,n in CLIPS.items()} for s in "lr"}
        feet={s:dict(clips={k:dict(growth_mm=10.) for k in CLIPS}) for s in "lr"}
        for s in data:data[s]["Kneel"].update(low_cm=1.,high_cm=4.,sample_cm=2.)
        panels(data,feet,0)
        for k,v in (("open",[0]),("through",[(7,["cap"])]),("frames",232),("high_cm",float("nan"))):
            bad=deepcopy(data)
            bad["r"]["Kneel"][k]=v
            with self.assertRaises(ValueError):panels(bad,feet,0)
        for i,value in enumerate((12.,18.,26.)):
            feet["l"]["clips"]["Kneel"]["growth_mm"]=value
            with self.assertRaises(ValueError):panels(data,feet,i)

    def test_views_and_identity(self):
        self.assertCountEqual(VANTAGE.values(),KNEES)
        self.assertEqual(len(set(SELECTED)),8)
        self.assertTrue(set(SELECTED)<=set(VANTAGE)|set(FITTING))
        self.assertFalse(set(VANTAGE)&set(FITTING))
        self.assertTrue(all(len(v.split())==6 for v in KNEES.values()))
        for team,roster in cast().items():
            self.assertEqual(assign(team,reversed(ROSTER[team])),roster)
            larger=assign(team,["99",*ROSTER[team]],roster)
            self.assertTrue(all(larger[k]==v for k,v in roster.items()))
            self.assertEqual(len({v["kit"] for v in roster.values()}),3)
