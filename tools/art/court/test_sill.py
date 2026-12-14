"""Scale, ground contact and repeatability of the removable window dressings."""
import unittest
import numpy as np
from sill_form import PLACES,build


class TestSill(unittest.TestCase):
    def test_repeatable_and_independent(self):
        site="greybox_01/village_house_4"
        examples={k:build(site,k) for k in PLACES}
        for code in reversed(PLACES):
            m=examples[code]
            copy=build(site,code)
            self.assertEqual(copy.points,m.points)
            self.assertEqual(copy.faces,m.faces)
            if PLACES[code]=="empty":
                self.assertFalse(m.faces)
                continue
            self.assertNotEqual(m.points,build("next",code).points)
            self.assertEqual(len({i for f in m.faces for i in f[0]}),len(m.points))
            pts=np.array(m.points)
            self.assertTrue(np.isfinite(pts).all())
            self.assertLess(np.max(abs(pts[:,0])),.539)
            self.assertGreater(pts[:,1].min(),-.165)
            self.assertLess(pts[:,2].max(),.9)
            for idx,*_ in m.faces:
                a,b,c=pts[list(idx[:3])]
                self.assertGreater(np.linalg.norm(np.cross(b-a,c-a)),1e-11)

    def test_back_plate_or_sill_contact(self):
        for k in PLACES:
            m=build("greybox_01/village_house_4",k)
            if not m.faces:
                continue
            p=np.array(m.points)
            if PLACES[k]=="ivy":
                self.assertLess(p[:,1].min(),0.)
                self.assertTrue(np.any((p[:,2]<-.10)&(p[:,1]<0)))
            else:
                low=p[p[:,2]<.035]
                self.assertLess(low[:,1].max(),.157)
                self.assertAlmostEqual(low[:,2].min(),.034)


if __name__=="__main__":
    unittest.main()
