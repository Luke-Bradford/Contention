"""Street geometry, variation, film and comparison checks with no Unreal dependency."""
from collections import Counter
import random,unittest
import numpy as np
from test_proof import Geometry
from fronts import build,PLOTS
from front_details import PRINTS
from front_check import camera,street,POSES,shot
from front_bake import exposure


class Audit(Geometry):
    def __init__(self):
        super().__init__()
        self.sites={}

    def register(self,key,data,face):
        if key in self.sites:
            raise ValueError(key)
        self.sites[key]=dict(centre=data[0],width=data[1],height=data[2],face=face)


def model(plot):
    obj=Audit()
    build(obj,plot)
    return obj


class Fronts(unittest.TestCase):
    def test_spacing(self):
        self.assertEqual(PLOTS[21].right,PLOTS[23].left)
        self.assertLess(PLOTS[23].right,1.09)
        self.assertGreater(PLOTS[37].left,18.39)
        row=[*PLOTS.values()]
        self.assertEqual({len(p.floors)-1 for p in row},{2,5,6})
        self.assertEqual(len({p.roof for p in row}),3)
        self.assertEqual(len({p.half for p in row}),3)
        self.assertEqual(len({p.setback for p in row}),3)
        for plot in row:
            self.assertLess(plot.floors[-1],18)
            self.assertGreater(min(np.diff(plot.floors)),2.7)
            self.assertGreater(min(z for _,_,_,_,_,pts in model(plot).parts for x,y,z in pts),-.4)

    def test_register_and_pipes(self):
        # The corner's west side and the rear wall have separate coordinates.
        for n,p in PLOTS.items():
            sites=model(p).sites
            self.assertEqual(len(sites),{21:73,23:22,37:75}[n])
            for key,s in sites.items():
                if s["face"] in ("Books","Panel","Print"):
                    x,y,z=s["centre"]
                    if y<1:
                        for drain in p.drains:
                            self.assertGreater(abs(drain-x),s["width"]/2+.09,(n,key,drain))
            self.assertIn("Court/0/entry",sites)
        self.assertIn("Angle/0/entry",model(PLOTS[21]).sites)

    def test_order_and_repeats(self):
        before=random.getstate()
        row={n:model(p) for n,p in PLOTS.items()}
        for n in reversed(row):
            p=PLOTS[n]
            p.roll("balcony/0").random()
            again=model(p)
            self.assertEqual(again.parts,row[n].parts)
            self.assertEqual(again.sites,row[n].sites)
        self.assertEqual(before,random.getstate())

    def test_stock(self):
        self.assertEqual(len(set(PRINTS)),4)
        for n,p in PLOTS.items():
            pictures=Counter(mat for _,_,_,_,mat,_ in model(p).parts if mat.startswith("Photo"))
            self.assertEqual(pictures,Counter(["Photo"+str(i) for i in range(4)] if n==23 else []))

    def test_moisture_follows_sill(self):
        p=PLOTS[23]
        sill=dict(centre=(.54,.207,5.13),width=1.612,height=1.88,face="Print")
        drift=exposure(p,{"one":sill},480)-exposure(p,{},480)
        # The chart samples texel centres, half a texel inside the boundary.
        x=round((.54+.846+12)*20-.5)
        self.assertEqual(int(drift[111].argmax()),x)
        self.assertGreater(drift[111,x],.42)
        self.assertEqual(drift[117,x],0)
        self.assertLess(drift[98,x],.18)
        self.assertEqual(np.count_nonzero(drift[:,x+12:]),0)

    def test_control(self):
        a=np.zeros((1080,1920,3),np.uint8)
        b=a.copy()
        for start in (150,638,1452):
            b[330:623,start:start+244]=128
        street(a,b)
        with self.assertRaises(ValueError):
            street(a,a)
        b[420:560,1100:1200]=255
        with self.assertRaises(ValueError):
            street(a,b)

    def test_camera_and_names(self):
        self.assertEqual(len(set(POSES)),20)
        self.assertEqual(shot("Fronts","row").name,"Fronts_04_row.png")
        ref=dict(eye_world_cm=[0,0,9000],eye_sim_m=[0,0],eye_z_m=90,roll_deg=0,
                 yaw_deg=-110,pitch_deg=-50,fov_h_deg=50,output_size=[1920,1080],
                 screen_percentage=100,dynamic_resolution_mode=0,scalability_level=3,
                 light_preset="overcast",ev100=11.96,frozen=False)
        camera(ref,ref,"game90")
        with self.assertRaises(ValueError):
            camera(ref,dict(ref,ev100=10),"game90")
        with self.assertRaises(AssertionError):
            camera(ref,dict(ref,pitch_deg=-41),"game90")
