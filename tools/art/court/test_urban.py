import unittest

from test_proof import Geometry
import urban


class TestCity(unittest.TestCase):
    def test_plan(self):
        lots,plots=urban.plan()
        self.assertEqual((lots,plots),urban.plan())
        self.assertEqual(len(plots),64)
        self.assertEqual(len({p[-1] for p in plots}),7)
        self.assertEqual(len({l.family for l in lots}),8)
        self.assertEqual(list(urban.conflicts(lots)),[])
        for lot in lots:
            x,y,u,v=lot.bounds()
            self.assertTrue(any(a<=x<u<=b and c<=y<v<=d for a,b,c,d,_ in plots),lot)

    def test_elevations(self):
        families=set()
        for i,lot in enumerate(urban.plan()[0]):
            if lot.family in ("twelve","villa"):
                continue
            m=Geometry()
            urban.residential(m,lot,i*79+5)
            self.assertTrue(m.parts)
            families.add(lot.family)
        self.assertEqual(families,{"panel","brick","shops","slab","garages","hall"})
