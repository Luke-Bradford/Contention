"""True holes, stable surface coordinates and the matching left and right assemblies."""
import unittest
from collections import Counter
import numpy as np
import footboard_form as board
from fleet_livery import roster
from footboard_project import changes,ASSET,CAB,PAINT,BASES


def solid(p,f):
    # Check every triangle, orientation of shared edges and signed volume.
    edges=Counter((i,j) for tri in f for i,j in zip(tri,np.roll(tri,-1)))
    if any(n!=1 or edges[j,i]!=1 for (i,j),n in edges.items()):raise ValueError("Open seam")
    a,b,c=p[f].transpose(1,0,2)
    if min(np.linalg.norm(np.cross(b-a,c-a),axis=1))<=1.e-7:raise ValueError("Sliver")
    return np.sum(a*np.cross(b,c))/6


class RunningBoard(unittest.TestCase):
    def test_fit_and_budget(self):
        for i,n in enumerate((4032,824,24)):
            xyz,f,kind=board.Form(i).geometry()
            self.assertEqual(len(f),n)
            self.assertEqual(len(kind),n)
            self.assertGreater(solid(xyz,f),0)
            self.assertTrue(np.all((xyz[:,2]>.79)&(xyz[:,2]<.93)))
            self.assertTrue(np.all((abs(xyz[:,1])>.89)&(abs(xyz[:,1])<1.22)))
            self.assertLess(abs(xyz[:,0]).max(),1.)
            self.assertTrue((kind>10).all())
            a,b=np.split(xyz,2)
            np.testing.assert_allclose(a,b*[1,-1,1])
            np.testing.assert_array_equal(f[:n//2],f[n//2:,::-1]-len(a))
            if i==0:
                self.assertEqual(sum(kind==board.BOOT),2*72*12)
                self.assertEqual(sum(kind==board.BOLT),2*5*20)

    def test_real_aperture(self):
        obj=board.Form(0)
        obj.vent(0)
        p=np.asarray(obj.p)
        f=np.asarray(obj.f)
        self.assertTrue(115000<solid(p,f)<130000)
        # A centre line parallel to Y must pass through without hitting any face.
        for tri in p[f]:
            pts=tri[:,[0,2]]-[0,870]
            self.assertTrue(any((pts[:,i]>0).all() or (pts[:,i]<0).all() for i in range(2)))

    def test_old_parts(self):
        for side in (-1,1):
            lo=np.array([-1.15,.996,.803])
            hi=np.array([1.11,1.186,.905])
            if side<0:lo[1],hi[1]=-hi[1],-lo[1]
            self.assertTrue(board.old_parts(0,60,lo,hi,0))
            self.assertFalse(board.old_parts(1,60,lo,hi,0))
            self.assertFalse(board.old_parts(0,60,lo,hi,2))
            self.assertFalse(board.old_parts(0,60,lo+[.01,0,0],hi,0))

    def test_direction_check(self):
        from footboard_check import check_levels
        base=dict(vertices=12,triangles=4,bad=0,short=0,shortest=.99,maxDot=.01)
        stock=[[base]]
        levels=[{"tris":4}]
        proof=[[dict(vertices=12,tris=4,count=0,short=0,worst=.01)]]
        check_levels(stock,stock,levels,proof)
        for invalid in (dict(short=1),dict(shortest=0),dict(maxDot=.25),dict(bad=1),
                        dict(vertices=11),dict(triangles=3),dict(maxDot=float("nan"))):
            with self.assertRaises(ValueError):
                check_levels([[dict(base,**invalid)]],stock,levels,proof)

    def test_misread_three(self):
        from footboard_check import open_three,distance
        from footboard_print import ink
        from footboard_project import HERE
        code=(HERE/"footboard_door.ush").read_text()
        corrected=ink(code)
        self.assertNotEqual(code,corrected)
        with self.assertRaises(ValueError):ink(corrected)
        stamp=np.zeros((177,180),dtype=bool)
        stamp[38:140,68:80]=True
        for y in (38,81,126):stamp[y:y+12,31:80]=True
        open_three(stamp)
        closed=stamp.copy()
        closed[38:140,27:40]=True
        self.assertGreater(distance(stamp,closed),.15)
        self.assertEqual(distance(stamp,stamp),0)
        with self.assertRaises(ValueError):open_three(closed)

    def test_check_reflectors_and_motion(self):
        import footboard_track as track
        texture=np.random.default_rng(173).normal(size=(28,28))
        rows=[dict(x=x,lights=[[x-62,593],[x+130,593]]) for x in range(401,1401,7)]
        symbols=[texture]*len(rows)
        result=track.check(rows,symbols)
        self.assertAlmostEqual(result["aligned"][1],1.)
        rows[20]["lights"][0][1]=622
        with self.assertRaises(ValueError):track.check(rows,symbols)
        rows[20]["lights"][0][1]=593
        symbols[85]=np.roll(texture,7,axis=0)
        with self.assertRaises(ValueError):track.check(rows,symbols)

    def test_door_pairs_and_zoom(self):
        from footboard_gallery import parked
        from footboard_check import ROW
        rows={m:{v:(m+v,None) for v in ROW} for m in ("Control","Tyre","Identical","Stock","Ochre")}
        item,*rest=parked(rows,str)
        self.assertEqual(len(item["views"]),13)
        self.assertEqual(item["sheets"]["Three doors"],dict(Left="No. 87",Middle="No. 46",Right="No. 30"))
        self.assertEqual(list(item["sheets"]["Doors in sun"].values()),[f"No. {n} in sun" for n in (87,46,30)])
        for i,n in enumerate((87,46,30)):
            for suffix,label in (("",""),("Sun"," in sun")):
                key="No. "+str(n)+label
                self.assertEqual(item["views"][key],"Ochredoor"+str(i)+suffix)
                self.assertEqual(item["installed"][key],"Identicaldoor"+str(i)+suffix)
        self.assertEqual(rest[-1]["enlarge"]["Same paint · 40 m"],3)

    def test_mounted_camera(self):
        from footboard_check import ROW,SHOTS
        from fleet_livery import PARK
        self.assertEqual({k:ROW[k] for k in SHOTS},SHOTS)
        for i,(x,y,z,angle) in enumerate(PARK):
            key="door"+str(i)
            self.assertEqual(ROW[key],ROW[key+"Sun"])
            a,b,h,pitch,yaw,fov=map(float,ROW[key].split())
            t=np.deg2rad(angle)
            m=np.array([[np.cos(t),np.sin(t)],[-np.sin(t),np.cos(t)]])
            np.testing.assert_allclose(m@[100.*a-x,-100.*b-y],[-10,232],atol=.001)
            self.assertAlmostEqual(h-z*.01,1.39)
            self.assertEqual((pitch,yaw-angle,fov),(-5.2,-90,87))

    def test_independent_numbers(self):
        import json
        from footboard_marks import markings,trial
        stored=trial()
        keys=[*stored,*(f"unit/{i}" for i in range(97))]
        full=markings(keys,stored)
        self.assertEqual(set(full.values()),{f"{n:02d}" for n in range(100)})
        self.assertEqual(full,markings(reversed(keys),stored))
        self.assertEqual(full,markings(keys[::5],json.loads(json.dumps(full))))
        self.assertEqual({k:full[k] for k in stored},stored)
        with self.assertRaises(ValueError):markings(["new"],full)
        for invalid in ({"a":"04","b":"04"},{"a":"3"},{"a":6},{"a":"１２"}):
            with self.assertRaises(ValueError):markings(keys,invalid)

    def test_door_numbers_and_existing_slots(self):
        forward=roster()
        reverse=roster(reversed(list(forward)))
        def paint(items):
            return {key:int(9*v["film"][0]+4*v["film"][1])%100 for key,v in items.items()}
        self.assertEqual(paint(forward),paint(reverse))
        self.assertEqual(paint(forward),{"11":87,"22":46,"32":30})
        for k in BASES:self.assertFalse(changes(k))
        self.assertEqual(changes("Current"),{ASSET,PAINT})
        for k in ("Tyre","Ochre","Identical"):
            self.assertEqual(changes(k),{CAB,PAINT})
