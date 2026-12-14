"""Side projections, contacts, material controls and gallery grouping."""
import unittest
import numpy as np
from enamel_mask import project,raster,contact,byte,H,ROWS,W
from enamel_check import validate_variation
from enamel_gallery import install
from enamel_track import compare
import rim_check,drive_gallery


class Paint(unittest.TestCase):
    def test_projections(self):
        # Near and far door pivots must stay on the same projected seam.
        pts=np.array([[-.902,-1.041,1.54],[-.902,1.041,1.54],[2.839,1.2775,.446],[-2.774,-1.2775,2.37]])
        for i in range(3):
            u,v,d=project(pts,i).T
            self.assertTrue(((0<u)&(u<W)&(0<v)&(v<H)).all())
            self.assertLessEqual(ROWS[i]+H,W)
            np.testing.assert_allclose(u[0],u[1])
            if i<2:
                self.assertGreater(d[i],0)
                self.assertLess(d[1-i],0)
                self.assertEqual(v[0],v[1])
            else:
                self.assertGreater(v[0],v[1])
                np.testing.assert_allclose(d,pts[:,2])

    def test_depth_at_centres(self):
        a=np.array([[0,0,1.],[5,0,2],[0,5,1]],np.float32)
        b=a.copy()
        b[:,2]=1.4
        outside=a.copy()
        outside[:,0]-=8
        p=raster(np.array([a,b,outside,a*0]),5,6)
        q=raster(np.array([b[::-1],a[::-1]]),5,6)
        np.testing.assert_allclose(p,q)
        np.testing.assert_allclose(p[0],[1.4,1.4,1.5,1.7,1.9])
        self.assertEqual(np.count_nonzero(p),15)

    def test_wear_direction(self):
        sheet=np.tile(np.arange(126,dtype=np.float32)*.0002,(128,1))
        lo,hi=contact(sheet)
        self.assertLess(max(a[:,27:-27].max() for a in (lo,hi)),.00001)
        sheet[:,63:]+=.041
        lo,hi=contact(sheet)
        self.assertGreater(lo[49,62],.76)
        expected=sum(w*(1.-r*.0002/(.0014+.00135*r)) for r,w in ((2,.43),(5,.29)))
        self.assertAlmostEqual(hi[49,63],expected,places=5)
        self.assertEqual(lo[49,63]+hi[49,62],0)
        np.testing.assert_array_equal(byte(np.array([-1.,.5,2.])),[0,128,255])

    def test_three_vehicles(self):
        validate_variation({"cloud":[100,3,116]})
        for row in ([0,0,90],[310,3,20],[20,50,30]):
            with self.assertRaises(ValueError):validate_variation({"cloud":row})

    def test_tracking(self):
        p=np.random.default_rng(3).random((29,76))
        match,shift=compare(np.stack([p,.7*p+.11,np.roll(p,24,axis=1)]),0)
        np.testing.assert_allclose(match[:2],[1.,1.])
        self.assertLess(match[2],.08)
        self.assertAlmostEqual(shift[2],1.)
        with self.assertRaises(ValueError):compare(np.zeros((4,29,76)),0)

    def test_one_group(self):
        names=rim_check.TITLES+drive_gallery.TITLES
        group=[dict(name=k) for k in names]
        page=dict(review=dict(units=[dict(name="other"),*group,dict(name="last")]))
        for _ in range(2):install(page,group)
        self.assertEqual([r["name"] for r in page["review"]["units"]],["other",*names,"last"])
        with self.assertRaises(ValueError):install(page,group[::-1])


if __name__=="__main__":unittest.main()
