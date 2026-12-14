"""Check the glass selection, seam overlap and reduced trim independently of the FBX."""
import unittest
import numpy as np
import motor_form as f
from motor_detail import support

PANE=[(-.6798,.9918,1.7873),(.4986,.992,1.7865),(.2991,.9164,2.1158),(-.7138,.9162,2.117)]


class TestMotor(unittest.TestCase):
    def test_mirror_has_an_arm(self):
        mask=np.zeros((122,127),bool)
        mask[21:78,12:53]=True
        mask[58:,62:]=True
        self.assertFalse(support(mask))
        mask[64:68,52:63]=True
        self.assertTrue(support(mask))

    def test_arm_on_the_far_mesh(self):
        m=f.Fittings(2)
        f.doors(m)
        for side in (-1,1):
            links=[q for k,q in m.faces if k=="rubber" and q[:,2].max()>1.9
                   and min(side*q[:,1])<1.0 and max(side*q[:,1])>1.14]
            self.assertGreaterEqual(len(links),4)

    def test_glass_and_seals(self):
        self.assertEqual(f.aperture(PANE[:3]),("driver1",True))
        self.assertEqual(f.aperture([PANE[0],PANE[1],(-.6829,.986,1.817)]),("driver1",False))
        # The narrow strip over the front pane is a retained part of the return.
        self.assertIsNone(f.aperture([(.563,-.1148,2.115),(.563,-.834,2.115),(.5386,-.8189,2.0898)]))
        self.assertIsNone(f.aperture([PANE[0],PANE[1],(.516,1.022,1.782)]))

    def test_outward(self):
        for s in (-1,1):
            pane=f.order(np.array(PANE)*[1,s,1])
            self.assertGreater(np.cross(pane[1]-pane[0],pane[2]-pane[0])[1]*s,0)
            inner=f.spread(pane,-.014,-.013)
            self.assertLess(np.ptp(inner[:,0]),np.ptp(pane[:,0]))
            self.assertLess(np.ptp(inner[:,2]),np.ptp(pane[:,2]))

    def test_decreasing_trim(self):
        sizes=[]
        for lod in (0,1,2):
            faces=f.build({"driver1":PANE},lod)
            self.assertEqual(sum(k=="glass" for k,q in faces),1)
            self.assertTrue(all(k in f.PAINT and len(q)>=3 for k,q in faces))
            self.assertTrue(all(len(np.unique(q,axis=0))==len(q) for k,q in faces))
            sizes.append(sum(len(q)-2 for k,q in faces))
        self.assertGreater(sizes[0],sizes[1])
        self.assertGreater(sizes[1],sizes[2])
