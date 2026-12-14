"""Portable checks for the seven replaced planter locations and their cameras."""
from collections import Counter
import re
import unittest
import numpy as np
from bloom_battle import HERE,FOCUS,POSES,GABLE,HIP,bounds
from bloom_form import plant,transform,project_face,FITS,TOP,FINISH


class Planting(unittest.TestCase):
    def test_address_seed(self):
        for site,places in FITS.items():
            for code,style in places.items():
                a=plant("greybox_01/"+site,code)
                b=plant("greybox_01/"+site,code)
                self.assertEqual((a.points,a.faces),(b.points,b.faces))
                if style!="empty":
                    self.assertNotEqual(a.points,plant("another/"+site,code).points)

    def test_feet_and_brackets(self):
        for site,places in FITS.items():
            for code,style in places.items():
                a=plant("greybox_01/"+site,code)
                if style=="empty":
                    self.assertFalse(a.faces)
                    continue
                xyz=np.asarray(a.points)
                self.assertLess(abs(xyz[:,0]).max(),.59)
                self.assertGreaterEqual(xyz[:,1].min(),-.165)
                self.assertLessEqual(xyz[:,1].max(),.453)
                self.assertLessEqual(xyz[:,2].max(),.73)
                if style=="ivy":
                    self.assertLess(xyz[:,2].min(),0.)
                    self.assertGreater(xyz[:,2].min(),-.31)
                else:
                    self.assertAlmostEqual(xyz[:,2].min(),TOP[site])

    def test_face_coordinates(self):
        seen=Counter()
        for site,places in FITS.items():
            for code in places:
                a=plant("greybox_01/"+site,code)
                tris=[]
                for indices,slot,*_ in a.faces:
                    surface=FINISH.get(a.slots[slot],"SillTint")
                    uv=project_face([a.points[i] for i in indices],surface)
                    seen[surface]+=1
                    tris.append(uv[:3])
                if tris:
                    pts=np.array(tris,dtype=np.float32)
                    pts[:,:,1]=1-pts[:,:,1]
                    short=pts.astype(np.float16).astype(float)
                    self.assertGreater(np.abs(np.linalg.det(short[:,1:]-short[:,:1])).min(),1.e-10)
        self.assertEqual(set(seen),{"SillTint","Oak","Zinc","Clay"})

    def test_rotated_sill(self):
        origin=(4.,5.,1.3)
        for normal in [(0,1),(.8,-.6),(-1,0)]:
            p=np.array(transform(origin,normal,(.15,.23,.07)))-origin
            self.assertAlmostEqual(p[:2]@normal,.23)
            self.assertAlmostEqual(np.linalg.norm(p[:2]),np.hypot(.15,.23))
            self.assertAlmostEqual(p[2],.07)

    def test_schedule(self):
        script=(HERE/"bloom.ps1").read_text()
        lines=script.split("$poses=[ordered]@{")[1].split("}")[0]
        cameras=dict(re.findall(r'(\w+)="([-\d. ]+)"',lines))
        self.assertEqual(tuple(cameras),POSES)
        self.assertEqual(cameras["repeat"],cameras["face"])
        for k in POSES:
            if k.endswith("Sun"):
                self.assertEqual(cameras[k],cameras[k[:-3]])
        for site,path in zip(("village_house_4","village_house_5"),(GABLE,HIP),strict=True):
            self.assertEqual({i for p,i in FOCUS.values() if p==path},set(FITS[site]))

    def test_window_must_be_visible(self):
        cam=dict(eye_world_cm=[0,0,100],pitch_deg=0,yaw_deg=0,roll_deg=0,
                 fov_h_deg=65,fov_axis="horizontal",output_size=[1920,1080])
        info=dict(planting={"1":dict(centre=(0,0,1),normal=(-1.,0.))},centroid_map_m=[8,0])
        y,x=bounds(info,1,cam)
        self.assertTrue(y.start<540<y.stop and x.start<960<x.stop)
        for pos in ([8,60],[-8,0]):
            info["centroid_map_m"]=pos
            with self.assertRaises(ValueError):
                bounds(info,1,cam)
