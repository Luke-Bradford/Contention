"""Actual selector inputs, map dimensions and matched evidence for two prop slots."""
import unittest
from dataclasses import asdict
import json
from copy import deepcopy
from unittest.mock import patch
import numpy as np
from trailer_bundle import members
from trailer_check import (placement,model,camera,measure,validate,contacts,VIEWS,PLOTS,FILES,DEST,NAMES,
                           SHOP,FARM,SLOTS,POSES)


def plan():
    return {"features":[dict(id=ident,asset="trailer",type="vehicle",
                            polygon=[[x,y],[x+w,y],[x+w,y+2],[x,y+2]])
                         for ident,x,y,w in zip(PLOTS,(552,224),(496,386),(4,6))]}


class Trailers(unittest.TestCase):
    def test_archive_refuses_unrelated_packages_and_old_registry(self):
        with patch("trailer_bundle.digest",return_value="a"*64):
            with self.assertRaisesRegex(ValueError,"Reopen current"):
                list(members({},{"packages":"b"*64}))
            with self.assertRaisesRegex(ValueError,"Check registry"):
                list(members({},{"packages":"a"*64,"files":{"Content/Maps/Battle.umap":"c"*64}}))

    def test_slot_assignment_and_reorder(self):
        data=plan()
        sites=placement(data,dict(seed=244))
        self.assertEqual([sites[k]["hash"] for k in PLOTS],[3615659428,916633755])
        self.assertEqual([sites[k]["angle"] for k in PLOTS],[0,180])
        self.assertEqual([sites[k]["name"] for k in PLOTS],list(NAMES))
        data["features"].reverse()
        self.assertEqual(placement(data,dict(seed=244)),sites)
        with self.assertRaises(ValueError):
            placement(data,dict(seed=245))
        data["features"][0]["polygon"][0][0]+=2
        with self.assertRaises(ValueError):
            placement(data,dict(seed=244))

    def test_bodies_have_clearance_for_wheels_and_drawbar(self):
        for t in (SHOP,FARM):
            self.assertGreater(t.floor,t.tyre*2+t.clearance+.034)
            self.assertGreater(t.tip-t.head,1.)
            self.assertLess(t.back+.5,min(t.axles)-t.tyre)
            self.assertGreater(t.head-.235,max(t.axles)+t.tyre)
            self.assertAlmostEqual(t.posts[0],t.back+.038)
            self.assertAlmostEqual(t.posts[-1],t.head-.038)
        self.assertEqual(len(SHOP.axles),1)
        self.assertGreater(FARM.axles[1]-FARM.axles[0],FARM.tyre*2+.03)

    def test_wrong_pivot_materials_and_oversize(self):
        sites=placement(plan(),dict(seed=244))
        for i,t in enumerate((SHOP,FARM)):
            key=NAMES[i]
            ref=dict(size=[t.tip-t.back,2.,1.5],plot=PLOTS[i],name=key,
                     body=json.loads(json.dumps(asdict(t))),slots=list(SLOTS),units="metres",
                     front="+X",pivot_m=[0.,0.,0.],triangles=50,bounds=[[t.back,-1,t.clearance],[t.tip,1,1.5+t.clearance]])
            target="/Game/"+DEST.removeprefix("Content/")
            name="/Game/"+FILES[i].removeprefix("Content/").removesuffix(".uasset")
            info=dict(asset=name+"."+key,nanite=False,triangles=50,slots=list(SLOTS),
                      materials=[target+"/M_"+key+"_"+s+".M_"+key+"_"+s for s in SLOTS])
            result=dict(mesh=info,hulls=0)
            site=sites[PLOTS[i]]
            model(i,ref,result,site)
            for change in (dict(pivot_m=[.1,0,0]),dict(name="extra")):
                with self.assertRaises(ValueError):
                    model(i,dict(ref,**change),result,site)
            big=deepcopy(ref)
            big["bounds"][1][1]=1.41
            big["size"][1]=2.41
            with self.assertRaises(ValueError):
                model(i,big,result,site)
            for change in (dict(materials=[]),dict(nanite=True),dict(triangles=49)):
                with self.assertRaises(ValueError):
                    model(i,ref,dict(result,mesh=dict(info,**change)),site)

    def test_vanished_subject_or_changed_control(self):
        self.assertEqual(len(POSES),24)
        self.assertEqual(VIEWS["returning"],VIEWS["shop"])
        self.assertEqual(VIEWS["farmSun"],VIEWS["farm"])
        x=np.zeros((1080,1920,3),dtype=np.int16)
        y=x.copy()
        y[:120]=[70,111,105]
        with self.assertRaises(ValueError):
            validate("shop",measure("shop",{},y,x))
        with self.assertRaises(ValueError):
            validate("door",measure("door",{},y,x))
        y[300:500,500:830]=[70,111,105]
        validate("shop",measure("shop",{},y,x))
        with self.assertRaises(ValueError):
            validate("farm",measure("farm",{},y,x))

    def test_missing_or_floating_wheel(self):
        values={ident:dict(leg=-12,**{f"axle{i}_{s}":-11 for i in range(n) for s in (-1,1)})
                for ident,n in zip(PLOTS,(1,2))}
        contacts(values)
        values[PLOTS[0]]["axle0_1"]=11
        with self.assertRaises(ValueError):
            contacts(values)
        del values[PLOTS[0]]["axle0_1"]
        with self.assertRaises(ValueError):
            contacts(values)

    def test_matched_but_wrong_camera(self):
        cam=dict(output_size=[1920,1080],screen_percentage=100,scalability_level=2,
                 dynamic_resolution_mode=0,frozen=False,light_preset="overcast",ev100=11.86,
                 pitch_deg=-42.1778,yaw_deg=36.,roll_deg=0.,fov_h_deg=50.,
                 eye_sim_m=[191.28334,412.94968],eye_world_cm=[19128.334,-41294.968,4010],eye_z_m=40.1)
        camera("farm40",cam,cam)
        with self.assertRaises(AssertionError):
            camera("shop40",cam,cam)
