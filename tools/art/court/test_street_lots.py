"""The nine addresses keep their house data. The new street has explicit footprints."""
import json,unittest
from dataclasses import asdict
from street_lots import lots,cottage,row,THRESHOLD
from street_check import inspect


class Plots(unittest.TestCase):
    def test_space(self):
        houses=list(lots())
        self.assertEqual([p.number for p in houses],[k.no for k in row()])
        self.assertEqual([p.number for p in houses if abs(p.angle)==90],[31,36])
        self.assertGreater(len({round(b-a,2) for a,b in (p.limits for p in houses)}),5)
        for p,q in zip(houses,houses[1:]):
            self.assertEqual(p.limits[1],q.limits[0])
            self.assertLess(p.bounds()[1][1]+1,q.bounds()[0][1])

    def test_routes(self):
        for p in lots():
            self.assertEqual(p.place(0,THRESHOLD),p.door)
            self.assertLess(-9.45,p.fence)
            self.assertLess(p.fence+1.5,p.bounds()[0][0])
            self.assertLess(p.limits[0]+1.6,p.start[1])
            self.assertGreater(p.limits[1]-1.6,p.start[1])
            if abs(p.angle)==90:
                self.assertTrue(cottage(p.number))
                self.assertEqual(p.start[0],p.door[0])
                self.assertAlmostEqual(abs(p.start[1]-p.door[1]),2.77)
                if p.angle>0:self.assertLess(p.start[1]+.9,p.bounds()[0][1])
                else:self.assertGreater(p.start[1]-.9,p.bounds()[1][1])
            else:
                self.assertEqual(p.door,p.start)

    def test_wrong_door(self):
        stamp=dict(parcels=[asdict(p) for p in lots()],clear={str(p.number):.8 for p in lots()},
                   moved={"Bank Mixed "+str(p.number)+" main":p.number for p in lots()},
                   gardens=[dict(settings=dict(address=k.house.address,setback=p.start[0]-p.fence),
                                 door=p.start) for p,k in zip(lots(),row())])
        stamp=json.loads(json.dumps(stamp))
        inspect(stamp)
        stamp["gardens"][5]["door"]=stamp["gardens"][6]["door"]
        with self.assertRaises(ValueError):inspect(stamp)


if __name__=="__main__":unittest.main()
