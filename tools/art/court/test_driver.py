"""Geometry, repeatability and single-page presentation of the two cab occupants."""
import unittest
from collections import Counter
import numpy as np
from driver_form import build,wardrobe,hand,AXIS,CENTRE,RADIUS
from driver_project import CREW


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models={(k,lod):build(lod,k) for k in CREW.values() for lod in range(3)}

    def test_independent_ids(self):
        self.assertEqual(len({wardrobe(k)["knit"] for k in CREW.values()}),2)
        def record(k):
            parts=wardrobe(k)
            palette=parts.pop("palette")
            return parts,{tag:tuple(tint) for tag,tint in palette.items()}
        initial={str(i):record(str(i)) for i in range(256)}
        self.assertEqual(initial,{str(i):record(str(i)) for i in reversed(range(256))})
        self.assertEqual(len(set(row["yaw"] for row,_ in initial.values())),256)
        self.assertEqual(len(set(row["shirt"] for _,row in initial.values())),256)
        self.assertEqual(len(set(row["grip"] for _,row in initial.values())),1)
        for key in (None,""," 1","lane/1","a\0b"):
            with self.assertRaises(ValueError):wardrobe(key)

    def test_closed_outward(self):
        for m in self.models.values():
            p,f=m.finish()
            self.assertEqual(len(np.unique(f)),len(p))
            self.assertEqual(m.shells[0][0],0)
            self.assertEqual(m.shells[-1][1],len(f))
            edges=Counter((a,b) for face in f for a,b in zip(face,np.roll(face,1)))
            self.assertTrue(all(n==1 and edges[b,a]==1 for (a,b),n in edges.items()))
            for start,end in m.shells:
                tri=p[f[start:end]]
                q=tri-tri.mean((0,1))
                self.assertGreater(np.sum(np.cross(q[:,0],q[:,1])*q[:,2]),0)

    def test_fits(self):
        for (_,lod),m in self.models.items():
            p,f=m.finish()
            self.assertLessEqual(len(f),[10200,4500,850][lod])
            self.assertGreater(2159-p[:,2].max(),40)
            self.assertGreater(p[:,0].min(),-474)
            self.assertLess(p[:,2].min(),1246)
            for name in ("head","glasses","neck","hands","wheel","jacket"):
                self.assertIn(name,m.part)
            self.assertTrue(np.logical_and(np.array(m.colours)>=0,np.array(m.colours)<=1).all())
            self.assertEqual(len(m.colours),len(f))
            hands=p[f[np.asarray(m.part)=="hands"]].reshape(-1,3)
            for s in (-1,1):
                self.assertLess(np.min(np.linalg.norm(hands-hand(s),axis=1)),32)
                self.assertAlmostEqual(np.linalg.norm(hand(s)-CENTRE),RADIUS,delta=.001)
                self.assertAlmostEqual((hand(s)-CENTRE)@AXIS,0,4)

    def test_retains_costume_and_contact(self):
        for k in CREW.values():
            look=wardrobe(k)
            for lod in range(3):
                m=self.models[k,lod]
                self.assertEqual("watch cap" in m.part,look["knit"])
                self.assertEqual("visor" in m.part,not look["knit"])
                self.assertEqual(m.style["yaw"],look["yaw"])
                np.testing.assert_array_equal(m.style["palette"]["cap"],look["palette"]["cap"])
        for lod in range(3):
            def grab(k,part):
                m=self.models[k,lod]
                p,f=m.finish()
                return p[f[np.array(m.part)==part]]
            for part in ("wheel","hands","column"):
                np.testing.assert_array_equal(*(grab(k,part) for k in CREW.values()))

    def test_occupant_checks(self):
        from driver_check import validate
        window={k:56000 for k in ("face","faceSun","profile","profileSun","close0","close1","close2")}
        valid=dict(Current=(100000,200000,450))
        validate(window,valid)
        for key in window:
            with self.assertRaises(ValueError):validate({**window,key:1},valid)
        for values in ((4000,200000,20000),(100000,90000,0)):
            with self.assertRaises(ValueError):validate(window,dict(Current=values))

    def test_window_registration(self):
        from driver_track import window
        a,b=[np.zeros((640,1650,3),dtype=np.uint8) for i in range(2)]
        a[510:540,725:755]=b[510:540,725:755]=[48,98,145]
        a[440:465,720:760]=254
        self.assertEqual(window(a,b)[2:],(1000,0))
        self.assertEqual(window(a,a)[2:],(0,0))
        with self.assertRaises(ValueError):window(a,np.roll(b,11,axis=1))

    def test_wheel_comparison(self):
        from driver_track import wheel_differences
        a=np.zeros((1080,1920,3),np.uint8)
        b=a.copy()
        b[600:613,743:756]=255
        b[599:608,1136:1145]=120
        self.assertEqual(wheel_differences(a,b,900),[169,81])
        with self.assertRaises(ValueError):wheel_differences(a,b,72)

    def test_single_gallery(self):
        import driver_gallery as cab
        import drive_gallery as empty
        def rows(keys):return [dict(name=k) for k in keys]
        doc=dict(review=dict(units=rows(("Group",*empty.TITLES,"Farm"))))
        for _ in range(2):cab.install(doc,rows(cab.TITLES))
        self.assertEqual(doc["review"]["units"],rows(("Group",*cab.TITLES,"Farm")))
        self.assertEqual(len(cab.VIEWS),6)
        with self.assertRaises(ValueError):cab.install(doc,rows(cab.TITLES[::-1]))
        doc["review"]["units"].append(dict(name=cab.DRIVERS))
        with self.assertRaises(ValueError):cab.install(doc,rows(cab.TITLES))


if __name__=="__main__":unittest.main()
