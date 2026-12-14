"""Geometry, repeatability and local wear checks independent of Blender or Unreal."""
import unittest
import numpy as np
from home_mesh import dot,sub,cross,unit
from rose_house import House,LAYERS,masonry
from rose_roof import assemble,level,RANGES
from rose_weather import repairs
from rose_battle import match,sightline
from rose_fit import centroid,corners
from wall_weather import SCALE


def survey():
    # Minimal fixture at the real plot, including its four required entry cells.
    rows=[]
    for i,(x,y,dx,dy,width) in enumerate(((0,0,1,0,12),(12,0,0,1,8),(12,8,-1,0,12),(0,8,0,-1,8),
                                         (12,2,1,0,8),(20,2,0,1,6),(20,8,-1,0,8),(12,8,0,-1,6))):
        eave=6 if i<4 else 3
        top=[[0,eave],[width,eave]]
        if dy:
            top.insert(1,[width*.5,eave+2.812])
        rows.append(dict(origin=[x-28/3,y-13/3],axis=[dx,dy],normal=[dy,-dx],span=width,height=eave+3,top=top,
                        windows=[],index=i,pipes=[2.416] if i%2==0 else [],
                        uv=[[(340*(i%6)+8)/2048,(508*(i//6)+8)/2048],[(340*(i%6)+332)/2048,(508*(i//6)+500)/2048]]))
    for i,x in enumerate((5.,1.,7.,5.)):
        rows[i]["windows"].append(dict(kind="door" if i%2 else "window",x=x,sill=.17 if i%2 else 1.04,
                                       width=1.,head=2.21))
    for x in (1.42,4.49,7.46,10.35):
        rows[2]["windows"].append(dict(kind="window",x=x,sill=3.82,width=1.11,head=4.97))
    return dict(address="greybox_01/village_house_4",centroid=[526+28/3,468+13/3],walls=rows)


class TestRose(unittest.TestCase):
    def test_reject_same_sky_or_orchard_in_both_captures(self):
        for key,eye,z,p,y,old_pitch,old_yaw in (
                ("roof",[510.35,489.72],16.72,-18.65,35.3,23.,35.3),
                ("wing",[555.3,455.687],2.31,3.8,-130.1,-4.4,-43.9),
                ("front",[511.6,487.4],2.03,4.8,34,-6.3,34)):
            pose=dict(eye_sim_m=eye,eye_z_m=z,pitch_deg=p,yaw_deg=y)
            sightline(key,pose)
            with self.assertRaises(ValueError):
                sightline(key,dict(pose,pitch_deg=old_pitch,yaw_deg=old_yaw))

    def test_footprint_is_about_area_centroid_and_reflects_y(self):
        p=[[526,468],[538,468],[538,470],[546,470],[546,476],[526,476]]
        h=centroid(p)
        self.assertEqual(h,centroid(p[::-1]))
        np.testing.assert_allclose(h,[535+1/3,472+1/3])
        np.testing.assert_allclose(corners(p,h),[[-2800/3,-1100/3,0],[3200/3,1300/3,0]],atol=.0001)
        with self.assertRaises(ValueError):
            corners(p,[536,472])
        with self.assertRaises(ValueError):
            centroid([[0,0],[2,1],[4,2]])

    def test_rejects_camera_drift_or_wrong_light(self):
        pose=dict(eye_sim_m=[503.45,490.2],eye_world_cm=[50345,-49020,166],eye_z_m=1.66,
                  pitch_deg=-5.2,yaw_deg=30,roll_deg=0,fov_h_deg=68,output_size=[1920,1080],
                  scalability_level=2,screen_percentage=100,dynamic_resolution_mode=0,
                  frozen=True,light_preset="overcast",ev100=11.86)
        match("lane",pose,pose)
        with self.assertRaises(AssertionError):
            match("lane",pose,dict(pose,yaw_deg=31))
        with self.assertRaises(ValueError):
            match("frontSun",pose,pose)
        with self.assertRaises(ValueError):
            match("game40",pose,pose)

    def test_map_entry_and_chart(self):
        doc=survey()
        m=House(doc)
        for w in doc["walls"]:
            i=w["index"]
            m.begin(i,"sample")
            np.testing.assert_allclose(m.weather(m.p(.5*w["span"],w["height"]*.5,0),i),
                                       np.mean(w["uv"],axis=0)*[1,2])
        doc["walls"][3]["windows"][0]["x"]+=.12
        with self.assertRaises(ValueError):
            House(doc)

    def test_repeat_glass_orientation(self):
        a=masonry(survey())
        b=masonry(survey())
        self.assertEqual(a.panes,b.panes)
        self.assertEqual(a.points,b.points)
        self.assertEqual(len(set(v["seed"] for v in a.panes.values())),len(a.panes))
        for ids,s,col,i,j in a.faces:
            if a.slots[s]=="Glass":
                p,q,r=[a.points[k] for k in ids[:3]]
                n=unit(cross(sub(q,p),sub(r,p)))
                self.assertGreater(dot(n[:2],a.rows[i]["normal"]),.999)
                self.assertEqual(a.panes[j]["wall"],i)

    def test_repaired_sills_are_local(self):
        doc=survey()
        coat=np.full((1024*SCALE,2048*SCALE,3),255,dtype=np.uint8)
        repairs(coat,doc)
        w=doc["walls"][2]
        for x in (1.42,4.49,7.46,10.35):
            u=int((688+324*x/12)*SCALE)
            v=int((500-492*3.684/9)*SCALE)
            self.assertEqual(coat[v,u,1]<20,x>7)
        self.assertTrue((coat[:,0:680*SCALE]==255).all())
        self.assertTrue((coat[508*SCALE:]==255).all())

    def test_ridge_sag_and_two_roof_volumes(self):
        m=assemble(survey())
        self.assertEqual(set(m.slots),set(LAYERS))
        for i,(x0,x1,y,span,peak,bow) in enumerate(RANGES):
            sag=level(i,x0,0)-level(i,(x0+x1)/2,0)
            self.assertAlmostEqual(sag,bow)
            self.assertAlmostEqual(level(i,x1,span),peak-2.919)
            self.assertGreater(sag,.005)
            self.assertLess(sag,.15)
            self.assertTrue(any(f"roof/{i}/stack" in key for key in m.tags))
