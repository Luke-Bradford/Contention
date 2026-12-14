"""Regressions for the wrist joins and review contract. No Blender dependency."""
import unittest
from collections import Counter
from copy import deepcopy
import numpy as np
from cuff_check import movement,FITTING,VIEWS
from cuff_distance import count
from cuff_pattern import ring,connect,folds,tailor,shorten
from current_infantry import replace,CURRENT,OLD


class CuffTest(unittest.TestCase):
    def test_hem(self):
        t=np.arange(9)*2.*np.pi/9
        points=np.array([np.cos(t),t*0,np.sin(t)]).T
        outline=[(i,(i+1)%9) for i in reversed(range(9))]
        self.assertEqual(ring(outline,points),list(range(9)))
        for bad in (outline[1:],outline+[(0,5)],[(0,1),(1,2),(2,0),(4,5),(5,6),(6,4)]):
            with self.assertRaises(ValueError):
                ring(bad,points)

    def test_zip(self):
        def border(count,r,y):
            phase=np.arange(count)*2.*np.pi/count+.28
            return np.array([r*np.cos(phase)-1.,phase*0+y,r*.91*np.sin(phase)-4.]).T
        for level in range(3):
            pts=folds(level,"adc","r")
            layers=[border((17,12,7)[level],56.,-87.),*pts,border((15,7,3)[level],25.,-18.)]
            for a,b in zip(layers,layers[1:]):
                tris=connect(a,b)
                self.assertEqual(len(tris),len(a)+len(b))
                edges=Counter((i,j) for t in tris for i,j in zip(t,t[1:]+t[:1]))
                points=np.concatenate([a,b])
                for (i,j),n in edges.items():
                    self.assertEqual(n,1)
                    if (i<len(a))!=(j<len(a)):
                        self.assertEqual(edges[j,i],1)
                for tri in tris:
                    x,y,z=points[list(tri)]
                    radial=(x+y+z)/3+[1.,0.,4.]
                    radial[1]=0.
                    self.assertGreater(np.cross(z-x,y-x)@radial,0.)

    def test_shape(self):
        for team in ("adc","edp"):
            for i,n in enumerate((9,3,1)):
                left,right=[folds(i,team,s) for s in ("l","r")]
                self.assertEqual(len(left),n)
                self.assertFalse(np.allclose(left,right))
                self.assertTrue(np.isfinite(left).all())
                for a,b in zip(left,left[1:]):
                    self.assertTrue((b[:,1]>a[:,1]).all())
        p=np.array([[1.,-51.,1.],[1.,-28.,1.],[1.,24.,1.]])
        q=shorten(p,[0])
        np.testing.assert_array_equal(p[2],q[2])
        self.assertTrue((np.diff(q[:,1])>0).all())
        self.assertEqual(tailor(np.array([[10.,-142.,3.]]))[0,1],-142.)
        self.assertTrue(.187<float(np.float16(1.-.805))<.203)

    def test_guard(self):
        clips=dict(Walk=45,Run=45,Idle=240,Kneel=239,Prone=239,Crawl=47)
        state=dict(wrists={k:dict(frames=n,arm_hit=0,self_hit=0,mm=1.,glove_mm=5.) for k,n in clips.items()},
                   pockets={k:dict(frames=n,contact=0) for k,n in clips.items()})
        movement(state,0)
        for key,value in (("arm_hit",1),("self_hit",1),("frames",0),("mm",float("nan")),("glove_mm",12.)):
            row=deepcopy(state)
            row["wrists"]["Walk"][key]=value
            with self.assertRaises(ValueError):
                movement(row,0)
        state["pockets"]["Idle"]["contact"]=1
        with self.assertRaises(ValueError):
            movement(state,0)

    def test_colour_count(self):
        a=np.zeros((5,5,3),np.uint8)
        b=a.copy()
        b[1:5,2,0]=[255,20,11,255]
        b[1,2,2]=50
        self.assertEqual(count(a,b,(1,1,4,4)),dict(pixels=9,above10=3,above20=1,mean=286/9))
        self.assertEqual(count(a,b,(1,1,4,4)),count(b,a,(1,1,4,4)))
        with self.assertRaises(ValueError):
            count(a,b,(0,0,6,6))

    def test_one_review(self):
        self.assertTrue(set(FITTING.values())<=set(VIEWS))
        self.assertEqual(len(FITTING),6)
        self.assertIn("Sleeves and helmets",CURRENT)
        old=dict(review=dict(units=[dict(name=n) for n in OLD+("Sleeves and helmets",)]))
        with self.assertRaises(ValueError):
            replace(old,[dict(name=n) for n in CURRENT])
