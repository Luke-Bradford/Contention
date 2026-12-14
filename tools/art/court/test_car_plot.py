"""Use small artificial walls to test seam detection independently of the private mesh."""
import unittest

import numpy as np

from car_plot_check import seam,delta


class TestCarPlot(unittest.TestCase):
    def setUp(self):
        self.w=dict(index=3,uv=[[0,0],[1,1]],height=8.,span=4.,normal=[-1.,0.],origin=[0.,0.])
        self.p=np.zeros((128,128,3))
        self.n=self.p.copy()
        self.n[:,:,0]=-1.
        self.opening=dict(x=2.,sill=6.25)
        self.n[28:39,64,0]=1.
        self.p[28:39,64,0]=.73

    def test_locates_attic_boundary_and_samples_the_same_texels(self):
        depth,heights=seam(self.p,self.n,self.w,self.opening)
        self.assertAlmostEqual(depth,.73)
        a=np.zeros_like(self.p,dtype=np.uint8)
        a[39,64,0]=255
        self.assertEqual(delta(a,self.w,2.,heights),1.)
        self.assertEqual(delta(np.repeat(np.repeat(a,2,axis=0),2,axis=1),
                               self.w,2.,heights),1.)

    def test_depth_alone_does_not_identify_an_interior(self):
        self.n[:,:,0]=-1.
        with self.assertRaises(ValueError):
            seam(self.p,self.n,self.w,self.opening)

    def test_ambiguous_seams_are_rejected(self):
        self.n[35,64,0]=-1.
        self.p[35,64,0]=0.
        with self.assertRaises(ValueError):
            seam(self.p,self.n,self.w,self.opening)
