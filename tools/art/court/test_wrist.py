"""Synthetic skin whose steep weight transition stretches a single edge."""
import unittest
import numpy as np
from wrist_relax import optimise,simplex


class WristTest(unittest.TestCase):
    def test_support(self):
        mask=np.array([[True,False,True,True],[True,True,False,False]])
        weights=simplex(np.array([[.4,2.,-.1,.6],[2.,-1.,3.,4.]]),mask)
        np.testing.assert_allclose(weights.sum(axis=1),1.)
        self.assertTrue(np.all(weights[~mask]==0))
        self.assertTrue(np.all(weights>=0))
        self.assertEqual(weights[1,0],1.)

    def test_smoothing(self):
        p=np.array([[10.,0.,0.],[20.,0.,0.],[30.,0.,0.],[40.,0.,0.]])
        edges=np.array([[0,1],[1,2],[2,3]])
        w=np.array([[1.,0.,0.],[.95,.05,0.],[.05,.95,0.],[0.,1.,0.]])
        enabled=np.array([False,True,True,False])
        transforms=np.tile(np.eye(4),(5,3,1,1))
        transforms[:,1,0,3]=[10,12,14,18,20]
        adjusted=optimise(p,w,edges,enabled,transforms)
        np.testing.assert_allclose(adjusted.sum(axis=1),1.)
        np.testing.assert_array_equal(adjusted[~enabled],w[~enabled])
        self.assertTrue((adjusted[w==0]==0).all())
        self.assertLess(float(np.diff(adjusted[:,1]).max()),.6)
        np.testing.assert_allclose(adjusted,optimise(p,w,edges,enabled,transforms))
