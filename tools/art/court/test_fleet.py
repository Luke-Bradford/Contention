"""Checks for stable parked finishes and fitted luggage."""
from collections import Counter
import json
from random import Random
import unittest
from fleet_livery import roster,IDS,COATS,CARGO
from fleet_geometry import build


class Review(unittest.TestCase):
    def test_camera(self):
        from fleet_check import camera
        meta=dict(output_size=[1920,1080],screen_percentage=100,dynamic_resolution_mode=0,
                  scalability_level=2,fov_axis="horizontal",light_preset="overcast",frozen=False,
                  ev100=11.86,roll_deg=0.,height_above_ground_m=40.,pitch_deg=-42.1778,yaw_deg=34.,
                  fov_h_deg=50.,eye_sim_m=[482.39944,525.68738])
        camera("game40",meta)
        for key,value in (("frozen",True),("pitch_deg",-50),("fov_h_deg",74.),("light_preset","lowsun"),
                          ("eye_sim_m",[482.39,525.68738]),("ev100",11.8),("dynamic_resolution_mode",1)):
            with self.assertRaises(ValueError):
                camera("game40",{**meta,key:value})

    def test_unchanged_centre(self):
        from fleet_check import check_samples,DISTANCE,MODES
        samples={k:[400,0,378] for k in ("group","groupSun",*DISTANCE.values())}
        samples.update({m:[0,0,0] for m in MODES})
        check_samples(samples)
        for key,value in (("game90",[400,0,0]),("group",[400,430,378]),("Control",[250,0,0])):
            with self.assertRaises(ValueError):
                check_samples({**samples,key:value})

    def test_height_rounding(self):
        from fleet_check import same_camera
        m=dict(eye_world_cm=[4.,3.,4010.],eye_z_m=40.1,height_above_ground_m=40.,yaw_deg=34.)
        self.assertTrue(same_camera(m,{**m,"eye_world_cm":[4.,3.,4010.00001],"eye_z_m":40.1000001}))
        for prop,val in (("eye_world_cm",[4.001,3.,4010.]),("eye_z_m",40.10001),
                         ("height_above_ground_m",39.9999),("yaw_deg",34.00001)):
            self.assertFalse(same_camera(m,{**m,prop:val}))

    def test_publication(self):
        from fleet_check import install,TITLES
        from current_infantry import CURRENT,replace
        from test_current_infantry import rows
        from infantry_targets import TITLE
        data=dict(review=dict(units=rows((TITLE,*CURRENT,"Light transport","Three tractors"))))
        for _ in range(2):
            install(data,rows(TITLES))
            replace(data,rows(CURRENT))
        target=rows((TITLE,*CURRENT,*TITLES,"Light transport","Three tractors"))
        self.assertEqual(data["review"]["units"],target)
        with self.assertRaises(ValueError):
            install(data,rows(TITLES[::-1]))
        data["review"]["units"].append(rows(TITLES)[0])
        with self.assertRaises(ValueError):
            install(data,rows(TITLES))

    def test_car_placement(self):
        from fleet_check import placement
        from fleet_livery import PARK
        records=[]
        for key,pose in zip(IDS,PARK):
            records.append(dict(id=key,pose=list(pose),model="Cab.SM_FleetCab",look=roster()[IDS[1]],
                                paint="Material.MI_Transport_22",extra="actor"+key,cargo="Rolls.SM_Fleet_rolls"))
        placement(records,"Control")
        with self.assertRaises(ValueError):
            placement(records,"Individual")
        records[1]["extra"]=None
        with self.assertRaises(ValueError):
            placement(records,"Control")


class Finishes(unittest.TestCase):
    def test_equal_fleet(self):
        keys=list(map(str,range(4096)))
        assigned=roster(keys)
        Random(924).shuffle(keys)
        self.assertEqual(assigned,roster(keys))
        # Simulate a partial load and the arrival of another vehicle.
        saved=json.loads(json.dumps(assigned))
        self.assertEqual(assigned,roster(keys[::3],saved))
        larger=roster(["new",*keys],saved)
        self.assertNotIn("new",saved)
        self.assertEqual(assigned,{k:larger[k] for k in keys})
        members=list(assigned.values())
        for a,b in zip(members,members[1:]):
            self.assertNotEqual(a["coat"],b["coat"])
            self.assertNotEqual(a["load"],b["load"])
        counts=Counter((r["coat"],r["load"]) for r in members)
        self.assertEqual(set(counts),{(i,j) for i in COATS for j in CARGO})
        self.assertLessEqual(max(counts.values())-min(counts.values()),1)
        self.assertEqual(len({tuple(r["film"]) for r in members}),len(keys))
        # A repeated 3- or 9-vehicle cycle also has balanced counts.
        pairs=[(r["coat"],r["load"]) for r in members]
        for step in range(2,16):
            self.assertLess(sum(a==b for a,b in zip(pairs,pairs[step:])),len(pairs)*.2)

    def test_unique_saved_identity(self):
        for bad in [[""],["abc","abc"],[None],[" 7"],["a/b"],["x\0"]]:
            with self.assertRaises(ValueError):
                roster(bad)
        prior=roster()
        prior[IDS[0]]["film"][0]=.34
        with self.assertRaises(ValueError):
            roster(IDS,prior)

    def test_selection(self):
        self.assertEqual([(r["coat"],r["load"]) for r in roster().values()],
                         [("sage","bare"),("ochre","rolls"),("sand","tarpaulin")])
        self.assertGreater(max(r["film"][2] for r in roster().values())-
                           min(r["film"][2] for r in roster().values()),.4)

    def test_roof(self):
        for load in ("tarpaulin","rolls"):
            previous=10000
            for level in range(3):
                model=build(load,level)
                self.assertLess(len(model.faces),previous)
                previous=len(model.faces)
                self.assertEqual(len(model.swatches),len(model.faces))
                edges=Counter()
                for face,uv,smooth in model.faces:
                    for a,b in zip(face,face[1:]+face[:1]):
                        edges[a,b]+=1
                self.assertTrue(all(v==1 and edges[b,a]==1 for (a,b),v in edges.items()))
                for x,y,z in model.points:
                    self.assertTrue(-780<z<65 and abs(x)<736 and 2330<y<2890,(x,y,z))
                feet={(x>0,z>-300) for (x,y,z),label in zip(model.points,model.labels) if label=="foot" and y<2342}
                self.assertEqual(len(feet),4)
