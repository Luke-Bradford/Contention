"""Wrist orientation, atlas precision, helmet profile and camera coverage."""
import unittest
import numpy as np
from glove_project import TEAMS,MESH,PARENTS,FILES
from glove_pattern import chart,frame,MEASUREMENTS,level,lift
from glove_check import VIEWS,FITTING,previous


class GloveTest(unittest.TestCase):
    def test_handedness(self):
        for side,sign in (("l",1.),("r",-1.)):
            joints={"hand_"+side:[10.,100.,18.]}
            for x,name in zip((32,9,-10,-31),("index","middle","ring","pinky")):
                joints[name+"_01_"+side]=[10.+sign*x,208.,18.]
            o,a=frame(joints,side)
            np.testing.assert_allclose(a.T@a,np.eye(3),atol=.000001)
            self.assertGreater(a[2,2],.99)
            self.assertGreater(((joints["index_01_"+side]-o)@a)[0],30)

    def test_bind_coordinates(self):
        for x in range(-64,92,3):
            for y in (-57,0,98,109,146,175,202):
                u,v=np.float16(chart([x,y,0]))
                self.assertTrue(.5<u<.75 and 0.<v<.25)
                self.assertAlmostEqual((float(u)-.625)*840.,x,delta=.21)
                self.assertAlmostEqual((.875-float(np.float16(1.-float(v))))*1200.+70.,y,delta=.4)

    def test_shell(self):
        for team,(height,dy,dx) in MEASUREMENTS.items():
            for x,y in ((-80,61),(97,0),(0,-148)):
                for d in (-10.,-7.,0.,7.,10.):
                    z=height+(y+50.)*dy+x*dx+d
                    self.assertAlmostEqual(level(team,[x,y,z]),d)
                    self.assertAlmostEqual(lift(d),2.65 if abs(d)<10. else 0.)

    def test_inherited_views(self):
        self.assertEqual(len(VIEWS),27)
        self.assertEqual(set(VIEWS),set(FITTING.values())|set(previous.VIEWS))
        for key,pose in previous.VIEWS.items():
            self.assertEqual(VIEWS[key],pose)
        self.assertEqual(len(FILES),6)
        for team in TEAMS:
            self.assertTrue({MESH[team],*PARENTS[team]}<=FILES)
