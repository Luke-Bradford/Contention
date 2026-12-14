"""Address stability, contact and finite triangles for the distance model."""
import unittest
import numpy as np
from sill_distance import far
from sill_form import PLACES
from sill_slots import slots,street


class TestSillSlots(unittest.TestCase):
    def test_removal_and_street_order(self):
        example={f"street/{i}":slots(f"street/{i}") for i in range(256)}
        styles=set()
        for address,recipe in reversed(list(example.items())):
            self.assertEqual(slots(address),recipe)
            choices=[s.style for s in recipe if s.style!="empty"]
            self.assertIn(len(choices),(1,2,3))
            self.assertEqual(len(set(choices)),len(choices))
            styles.add(tuple(s.style for s in recipe))
            for s in recipe:
                self.assertTrue(all(.7<c<1.3 for c in s.tint))
                self.assertEqual(slots(address,{s.code}),[x for x in recipe if x.code!=s.code])
        self.assertGreater(len(styles),40)

    def test_adjacent_duplicates(self):
        addresses=[f"lane/{i}" for i in range(250)]
        result=street(addresses)
        self.assertEqual(result,street(addresses))
        for a,b in zip(addresses,addresses[1:]):
            for x,y in zip(result[a],result[b],strict=True):
                self.assertFalse(x.style==y.style!="empty")
            self.assertEqual(slots(b,{50},result[a]),[s for s in result[b] if s.code!=50])
        with self.assertRaises(ValueError):
            street(["plot","plot"])

    def test_single_material_mesh(self):
        total=0
        for code,kind in PLACES.items():
            site="greybox_01/village_house_4"
            m=far(site,code)
            if kind=="empty":
                self.assertFalse(m.points)
                continue
            self.assertEqual(m.slots,["Tint"])
            self.assertEqual(m.faces,far(site,code).faces)
            pts=np.array(m.points)
            self.assertTrue(np.isfinite(pts).all())
            self.assertLess(np.max(abs(pts[:,0])),.555)
            self.assertAlmostEqual(min(pts[:,2]) if kind!="ivy" else min(pts[:,1]),.034 if kind!="ivy" else -.002)
            for ids,slot,col,*_ in m.faces:
                total+=len(ids)-2
                self.assertTrue(all(0<=c<=1 for c in col))
                for k in range(1,len(ids)-1):
                    a,b,c=pts[[ids[0],ids[k],ids[k+1]]]
                    self.assertGreater(np.linalg.norm(np.cross(b-a,c-a)),1e-11)
        self.assertLessEqual(total,2000)


if __name__=="__main__":
    unittest.main()
