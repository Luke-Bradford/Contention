"""Check coordinates, the two atlas halves and separate weather along the wall."""
import unittest
import numpy as np
from farmwall_stone import blocks,uv
from farmwall_check import LABELS,POSES


class TestFarmWall(unittest.TestCase):
    def test_faces_and_caps_use_different_bands(self):
        for k,(x,y) in enumerate(((196.,351.),(196.,421.),(167.,361.),(247.,361.))):
            for flag in (False,True):
                a,b=uv(x,y,1.,flag)
                self.assertTrue(0<a<1)
                self.assertEqual(int(b*8),2*k)
            self.assertGreater(uv(x,y,1.23,True)[1],uv(x,y,0.,False)[1])

    def test_cap_grain_wraps_both_lips_without_crossing_the_chart(self):
        for x,y,top in [(192,351,1.30),(167,398,1.304)]:
            for d in (-.35,.35):
                point=(x,y-d) if y==351 else (x-d,y)
                u,v=uv(*point,top,True)
                a,b=uv(*point,top-.07,True)
                self.assertEqual(u,a)
                self.assertAlmostEqual((v-b)*8*2.68,d*.18)
                self.assertGreater((b*8)%1,(1.36+.34)/2.68)
                self.assertLess((b*8)%1,.98)

    def test_two_metre_cells_do_not_restart_the_chart(self):
        for y in (350.7,351.3,420.7,421.3):
            for x in range(168,247,2):
                a,b=uv(x-.01,y,.7)
                c,d=uv(x+.01,y,.7)
                self.assertAlmostEqual(c-a,.02/42.04)
                self.assertEqual(b,d)
            self.assertLess(uv(207.01,y,.7)[0],.02)
            self.assertGreater(uv(206.99,y,.7)[0],.98)

    def test_overlap_is_continuous_and_deterministic(self):
        z=np.linspace(-1.3,1.35,120)[:,None]
        x=np.linspace(-2.,2.,401)[None,:]
        a,h=blocks(1,x,z)
        b,q=blocks(1,x[:,145:],z)
        np.testing.assert_allclose(a[:,145:],b)
        np.testing.assert_allclose(h[:,145:],q)
        self.assertTrue(np.isfinite(a).all() and np.isfinite(h).all())
        self.assertTrue((a>=0).all() and (a<=1).all())
        self.assertGreater(np.ptp(h),.02)
        other,_=blocks(2,x,z)
        self.assertGreater(abs(a-other).mean(),.08)
        self.assertGreater(abs(a[:,:200]-a[:,200:400]).mean(),.08)

    def test_review_keeps_control_cameras_private(self):
        self.assertEqual(set(POSES)-set(LABELS.values()),{"returning","shop","elsewhere"})
        self.assertEqual(len(set(LABELS.values())),16)


if __name__=="__main__":
    unittest.main()
