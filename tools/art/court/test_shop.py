"""Building placement, real apertures, independent dressing and comparison behaviour."""
import json
import re
from pathlib import Path
from unittest import TestCase
import numpy as np
from shop_plan import Shop,PIVOT,WALLS,KEY,PLAN,ORIGIN,weather_uv,NORMAL
from shop_roof import assemble
from shop_check import compare,DETAIL,HIGH,POSES,SLOTS,model,check_pane,check_pavement,glass
from shop_plan import GRADE,local
from shop_glass import additions,component,OPENING,U,Z,X
import shop_panes as panes
from shop_project import NAME
from shop_front import SIGN

HERE=Path(__file__).resolve().parent


class TestCornerShop(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shop=assemble()

    def test_plot_and_centroid_match_game(self):
        p=np.asarray(self.shop.plan.data["polygon"])
        q=np.roll(p,-1,axis=0)
        d=p[:,0]*q[:,1]-p[:,1]*q[:,0]
        self.assertEqual(sum(d)/2,204)
        np.testing.assert_allclose((d@(p+q))/(3*sum(d)),np.add(ORIGIN,PIVOT))
        lo,hi=np.min(self.shop.points,axis=0),np.max(self.shop.points,axis=0)
        self.assertTrue(all(-2<=v<=.25 for v in lo[:2]))
        self.assertTrue(all(-.25<=v<=2 for v in hi[:2]-[18,14]))
        self.assertAlmostEqual(lo[2],-.075)
        self.assertTrue(10<hi[2]<10.4)
        self.assertEqual(self.shop.plan.data["construction"]["walls"],"brick_380")
        for row,rectangle in zip(self.shop.plan.plot["parts"],((0,0,10,14),(10,6,18,14))):
            a,b,c,d=rectangle
            self.assertEqual(row["polygon"],[[526+a,494+b],[526+c,494+b],[526+c,494+d],[526+a,494+d]])

    def test_actual_openings_and_drains(self):
        m=self.shop
        windows,entrances=set(),[]
        face_normals=[]
        for ids,slot,col,w,code in m.faces:
            mat=m.slots[slot]
            self.assertEqual(bool(code),mat=="Glass")
            if mat=="Glass":
                windows.add(code)
                a,b,c,d=np.array([m.points[i] for i in ids])
                self.assertGreater(np.dot(np.cross(b-a,c-a),[*NORMAL[WALLS[w][0]],0]),0)
            if mat=="Render":
                xyz=np.array([m.points[i] for i in ids])
                side,plane=WALLS[w][:2]
                axis=0 if side in "EW" else 1
                if np.max(abs(xyz[:,axis]-plane))<.00001:
                    face_normals.append((w,xyz[:,1-axis],xyz[:,2]))
        self.assertEqual(windows,set(m.pane_ids))
        self.assertEqual(len(windows),24)
        for w,opens in m.plan.walls.items():
            for o in opens:
                a,b,c,d=o.rect()
                if o.cell:
                    entrances.append(o.cell)
                for side,x,z in face_normals:
                    if w==side:
                        overlap=min(b,max(x))-max(a,min(x))>1.e-6 and min(d,max(z))-max(c,min(z))>1.e-6
                        self.assertFalse(overlap,(w,o,x,z))
                self.assertFalse(any(a-.12<u<b+.12 for u in WALLS[w][-1]))
        self.assertEqual(set(entrances),{(268,248),(265,254),(262,250),(265,246)})

    def test_repeatable_joins_and_cloth(self):
        repeat=assemble()
        self.assertEqual(self.shop.points,repeat.points)
        self.assertEqual(self.shop.faces,repeat.faces)
        self.assertEqual(set(self.shop.details[i] for i in (4,5,6,7)),{"blind","curtain"})
        self.assertEqual(set("POTRAVINY"),set(SIGN))
        self.assertGreater(self.shop.tags["W/fascia"],400)
        self.assertGreater(self.shop.tags["W/stock"],1800)
        self.assertGreater(self.shop.tags["felt"],260)

    def test_wire_ends_on_plaster(self):
        self.assertGreater(self.shop.tags["W/service box"],100)
        for opening in self.shop.plan.walls["W"]:
            l,r,b,t=opening.rect()
            self.assertFalse(l<5.165 and r>4.816 and b<5.21 and t>4.778)

    def test_each_wall_has_its_own_guarded_chart(self):
        for i,w in enumerate(WALLS):
            side,plane,a,b,h,t,_=WALLS[w]
            def uv(u,z):
                p=(plane,u,z) if side in "WE" else (u,plane,z)
                px=np.multiply(weather_uv(p,w),[4096,2048])
                return px-[i%4*1024,i//4*1024]
            np.testing.assert_allclose(uv(a,max(h,t)),[16,16])
            np.testing.assert_allclose(uv(b,0),[664,1000])
            self.assertEqual(self.shop.plan.chart(w)["index"],i)

    def test_shots_and_unchanged_view_rejected(self):
        script=(HERE/"shop.ps1").read_text().split("$poses=[ordered]@{")[1].split("}")[0]
        poses=re.findall(r'(\w+)="([\d. -]+)"',script)
        self.assertEqual([k for k,v in poses],list(POSES))
        self.assertEqual(len(set(POSES)),24)
        for k,v in poses:
            if k.endswith("Sun"):
                self.assertEqual(v,dict(poses)[k[:-3]])
        blank=np.zeros((1080,1920,3),np.int16)
        for k in ("facade","shop150","driveway"):
            with self.assertRaises(ValueError):
                compare(k,blank,blank)
        test=blank.copy()
        test[440:620,863:1048,0]=30
        self.assertGreater(compare("shop150",blank,test),31000)
        with self.assertRaises(ValueError):
            compare("driveway",blank,test)

    def test_material_binding_and_extent(self):
        slots=sorted(SLOTS)
        actual=dict(asset="/Game/Environment/Buildings/Meshes/"+NAME+"."+NAME,slots=slots,
                    triangles=55000,nanite=False,min_cm=[-924,-644,0],max_cm=[1084,844,998],
                    materials=[f"/Game/Bench/Field/Shop/M_Grocer_{s}.M_Grocer_{s}" for s in slots])
        spec=dict(plan=json.loads(json.dumps(self.shop.plan.describe())),pivot_m=[0,0,0],name=NAME,
                  slots=slots,openings=self.shop.pane_ids,triangles=55000,units="metres",ground_m=GRADE,
                  bounds=[[-9.24,-8.44,0],[10.84,6.44,9.98]])
        model(spec,actual)
        with self.assertRaises(ValueError):
            model(spec,dict(actual,materials=list(reversed(actual["materials"]))))
        with self.assertRaises(ValueError):
            model(dict(spec,bounds=[[-10.7,-8.44,0],[10.84,6.44,9.98]]),dict(actual,min_cm=[-1070,-644,0]))

    def test_only_one_sheet_and_case_swapped(self):
        source=self.shop
        sheets=[]
        for ids,slot,_,wall,num in source.faces:
            group=component([source.points[i] for i in ids])
            if group=="pane":
                sheets.append((wall,num,source.slots[slot]))
            elif group=="crate":
                self.assertIn(source.slots[slot],("Wood","Paint"))
        self.assertEqual(sheets,[("W",OPENING,"Glass")])
        m=additions()
        self.assertEqual(m.points,additions().points)
        area=0.
        for ids,slot,_,wall,num in m.faces:
            self.assertEqual(wall,"W")
            if m.slots[slot]=="Glass":
                self.assertEqual(num,OPENING)
                a,b,c=np.array([m.points[i] for i in ids])
                cross=np.cross(b-a,c-a)
                self.assertLess(cross[0],0.)
                area-=cross[0]/2
                for x,u,z in (a,b,c):
                    self.assertAlmostEqual(x,X)
                    self.assertTrue(U[0]<=u<=U[1] and Z[0]<=z<=Z[1])
            else:
                self.assertEqual(num,0)
        ratio=area/((U[1]-U[0])*(Z[1]-Z[0]))
        self.assertTrue(.15<ratio<.6)

    def test_broken_and_repaired_window_checks(self):
        self.assertEqual(glass(HERE,"restored","shop40").name,"Glass_12_restored_shop40.png")
        intact=np.zeros((1080,1920,3),np.uint8)
        damaged=intact.copy()
        damaged[325:775,810:1140,:]=28
        check_pane(intact,damaged,intact)
        for b,c in ((intact,intact),(damaged,damaged),(damaged+55,intact)):
            with self.assertRaises(ValueError):
                check_pane(intact,b,c)

    def test_sheet_locations_survive_reordering(self):
        m=self.shop
        faces=[(code,[m.points[i] for i in t]) for ids,slot,_,w,code in m.faces
               if m.slots[slot]=="Glass" for t in (ids[:3],(ids[0],*ids[2:]))]
        ids={str(k):v for k,v in m.pane_ids.items()}
        sheets=panes.register(ids,faces)
        self.assertEqual(panes.register(ids,reversed(faces)),sheets)
        self.assertEqual(panes.check(sheets),ids["3"]+"/1/lower")
        self.assertEqual(len({s["seed"] for s in sheets}),116)
        for col in range(3):
            y=10.85+(col-1)*4.6/3
            for role,height in (("lower",1.6),("transom",2.84)):
                point=panes.relative((.158,y,height))
                self.assertEqual(panes.find(sheets,3,point),f'{ids["3"]}/{col}/{role}')
                self.assertIsNone(panes.find(sheets,2,point))
            self.assertIsNone(panes.find(sheets,3,panes.relative((.158,y,2.59))))
        with self.assertRaises(ValueError):
            panes.register(ids,faces[1:])
        with self.assertRaises(ValueError):
            panes.register(ids,faces+[faces[0]])

    def test_grade_and_debris(self):
        self.assertAlmostEqual(local((*PIVOT,0))[2]-.10,.10)
        self.assertAlmostEqual(panes.relative((.158,10.85,1.64))[2],184.)
        clear=np.zeros((1080,1920,3),np.uint8)
        spill=clear.copy()
        spill[660:860,710:810,0]=50
        self.assertEqual(check_pavement(clear,spill,clear),(20000,0))
        for broken,restored in ((clear,clear),(spill,spill)):
            with self.assertRaises(ValueError):
                check_pavement(clear,broken,restored)
