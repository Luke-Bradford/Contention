"""Tests for the private three-load proof. No editor or saved output needed."""
from pathlib import Path
import re
import unittest
import numpy as np
from loads_cloth import make,NAMES,MAIN,RES,CHOICES
from loads_bake import lattice,transfer
from loads_check import POSES,MODES,shot,nearby,gait,visible,BAGS,FIGURES,INVALID
from loads_catalog import assign,KEYS


class Loads(unittest.TestCase):
    def test_saved_clothing(self):
        import json
        initial=assign(KEYS)
        self.assertEqual(initial,dict(zip(KEYS,("roll","cover","plain"))))
        self.assertEqual(initial,assign(reversed(KEYS)))
        ids=[f"new/{i:04}" for i in range(180)]
        saved=assign(ids+list(KEYS[1:]),json.loads(json.dumps(initial)))
        self.assertEqual(saved,assign(list(KEYS[1:])+list(reversed(ids)),initial))
        self.assertEqual(saved,assign(KEYS,saved))
        self.assertEqual(len(saved),183)
        self.assertTrue(all(saved[k]==initial[k] for k in KEYS))
        self.assertTrue(all(saved[a]!=saved[b] for a,b in zip(ids,ids[1:])))
        self.assertEqual(len(initial),3)
        with self.assertRaises(ValueError):
            assign(["a","a"])
        with self.assertRaises(ValueError):
            assign(["a"],{"a":"unknown"})

    def test_missing_character(self):
        picture=np.zeros((1080,1920,3),np.uint8)
        picture[119:134,202:220,2]=191
        picture[126:142,800:816,2]=192
        with self.assertRaises(ValueError):
            visible(picture)
        picture[133:148,1600:1620,2]=190
        visible(picture)

    def test_resolution(self):
        for key in NAMES:
            near=make(key,0)
            pts=lattice(near)
            size=pts.max(axis=(0,1))-pts.min(axis=(0,1))
            previous=len(near.faces)+1
            for level in range(3):
                m=make(key,level)
                self.assertLess(len(m.faces),previous)
                previous=len(m.faces)
                self.assertEqual(m.points,make(key,level).points)
                self.assertIn(MAIN[key],m.labels)
                self.assertEqual("bag" in m.labels,key=="roll")
                self.assertEqual(len(m.bones),len(m.points))
                for i in np.asarray(m.surface).ravel():
                    self.assertEqual(m.bones[i],"spine_03")
                x=lattice(m)
                span=x.max(axis=(0,1))-x.min(axis=(0,1))
                self.assertTrue((span>size*.70).all() and (span<size*1.15).all(),(size,span))
                self.assertLessEqual(abs(x[:,:,2].max()-pts[:,:,2].max()),62)
                self.assertEqual(x.shape[:2],RES[MAIN[key]][level])

    def test_uv(self):
        for key in NAMES:
            for level in range(3):
                m=make(key,level)
                uv=np.asarray([m.bake_uv(i) for i in range(len(m.faces))])
                self.assertTrue((uv>=0.).all() and (uv<=1.).all())
                mapped=uv[uv[:,:,0].max(axis=1)>.05]
                rows,sides=RES[MAIN[key]][level]
                self.assertEqual(len(mapped),2*sides*(rows-1))
                self.assertGreater(mapped[:,:,0].min(),.06)
                np.testing.assert_allclose(mapped.min(axis=(0,1)),[.0625,.03125])
                np.testing.assert_allclose(mapped.max(axis=(0,1)),[.96875,.96875])
                area=np.linalg.det(mapped[:,1:]-mapped[:,:1])*.5
                self.assertGreater(area.min(),0)
                self.assertAlmostEqual(float(area.sum()),.90625*.9375)
                drift=(CHOICES[key]["offset"]-.5)*.018
                for ids,coords,_ in m.faces:
                    self.assertEqual(len({m.bones[i] for i in ids}),1)
                    self.assertTrue(all(int(u*4)==int((u+drift)*4) for u,v in coords))

    def test_bake(self):
        for name in NAMES:
            hi,lo=make(name,3),make(name,0)
            rgba=transfer(hi,lo,96,64)
            self.assertEqual(rgba.shape,(64,96,4))
            self.assertTrue(((rgba>=0)&(rgba<=1)).all())
            self.assertTrue((rgba.std(axis=(0,1))>.015).all())
            self.assertTrue((abs(rgba[:,:,:2].mean(axis=(0,1))-.5)<.035).all())
            self.assertGreater(float(rgba[:,:,2].mean()),.7)

    def test_camera_list(self):
        script=(Path(__file__).parent/"loads.ps1").read_text()
        order=script.split("$poses=[ordered]@{",1)[1].split("}",1)[0]
        self.assertEqual(tuple(re.findall(r'(?m)^ +([A-Za-z0-9]+)="',order)),POSES)
        for mode in MODES:
            for i,key in enumerate(POSES,1):
                p=shot(Path("root"),mode,key)
                self.assertEqual(p.name,f"{mode}_{i:02}_{key}.png")
        self.assertIsNotNone(re.search(INVALID,"LoadErrors: While trying to load package /Game/Maps/Battle"))
        self.assertIsNotNone(re.search(INVALID,"LogMaterial: Warning: failed to compile"))
        self.assertIsNone(re.search(INVALID,"LogPython: Prepared private clothing comparison Roll"))

    def test_repeated_neighbour_and_motion(self):
        a=np.zeros((1080,1920,3),np.uint8)
        b=a.copy()
        def paint(box):
            x,y,w,h=box
            b[y:h,x:w]=200
        with self.assertRaises(ValueError):
            nearby(a,b)
        paint(BAGS[0])
        with self.assertRaises(ValueError):
            nearby(a,b)
        paint(BAGS[1])
        nearby(a,b)
        with self.assertRaises(ValueError):
            gait(a,b,True)
        paint(BAGS[2])
        with self.assertRaises(ValueError):
            nearby(a,b)
        for box in FIGURES:
            paint(box)
        gait(a,b,True)
        gait(a,a,False)
        with self.assertRaises(ValueError):
            gait(a,b,False)
