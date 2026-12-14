"""Independent construction and registration checks for the two angled volumes."""
from math import dist
import unittest
from home_mesh import sub,unit,dot
from linden_survey import SITE,feature
from linden_house import Linden,masonry,plan
from linden_roof import field,assemble
from rose_fit import centroid,corners
from rose_glass import register,locate


def survey():
    building=feature("dressing.json","buildings",SITE)
    hull=feature("map.json","features",SITE)["polygon"]
    origin=centroid(hull)
    rows=[]
    for i,p in enumerate(building["parts"]):
        v=p["polygon"]
        for a,b in zip(v,v[1:]+v[:1]):
            dx,dy=unit(sub(b,a))
            idx=len(rows)
            rows.append(dict(index=idx,part=i,axis=(dx,dy),normal=(dy,-dx),span=dist(a,b),
                             origin=sub(a,origin),height=p["ridge_m"],pipes=[],windows=[]))
    entries=[]
    # The two door cells meet the polygon at a corner. Keep the actual source offset.
    for entry in building["entrances"]:
        i,u,w={"W":(4,rows[4]["span"]-.58,1.),"E":(2,rows[2]["span"]-.55,.94),
               "N":(3,7/rows[0]["axis"][0],.91),"S":(0,7/rows[0]["axis"][0],.91)}[entry["side"]]
        row=rows[i]
        door=entry["kind"]=="door"
        row["windows"]=[dict(kind="door" if door else "window",x=u,width=w,
                             sill=.17 if door else 1.04,head=2.22 if door else 2.21)]
        pos=[x+y+z*u for x,y,z in zip(origin,row["origin"],row["axis"])]
        entries.append(dict(entry,wall_chart=i,aperture_width_m=w,opening_center_map_m=pos))
    return dict(address="greybox_01/"+SITE,centroid=origin,walls=rows,entries=entries)


class TestLinden(unittest.TestCase):
    def test_atlas_pixel_size_against_square_camera(self):
        from linden_density import project,measure
        import numpy as np
        c=dict(eye_world_cm=[0,0,0],roll_deg=0,pitch_deg=0,yaw_deg=0,fov_h_deg=90,
               fov_axis="horizontal",output_size=[2000,1000])
        # At ten metres a metre of north or height covers exactly 100 pixels.
        np.testing.assert_allclose(project(c,(10,1,1)),[900,400])
        with self.assertRaises(ValueError):
            project(c,(-10,0,0))
        w=dict(origin=[10,0],axis=[0,1],height=5.,span=10.,uv=[[0,0],[.5,.25]])
        pos,mm,px=measure(c,dict(centroid=[0,0],walls=[w]),0,1.,1.,(2000,1000))
        self.assertEqual(pos,[900,400])
        np.testing.assert_allclose(mm,[10,10])
        np.testing.assert_allclose(px,[1,1])

    def test_private_camera_positions(self):
        import re
        from linden_battle import HERE,POSES,TARGETS
        from rose_battle import sightline
        script=(HERE/"rose.ps1").read_text()
        poses=script.split("$poses=[ordered]@{")[-1].split("}")[0]
        from_script=dict(re.findall(r'(\w+)="([-\d. ]+)"',poses))
        self.assertEqual(tuple(from_script),POSES)
        for k,vals in from_script.items():
            if k.startswith("game"):
                self.assertEqual(vals,"538 530 36")
                continue
            self.assertIn(k,TARGETS)
            x,y,z,pitch,yaw,fov=map(float,vals.split())
            meta=dict(eye_sim_m=[x,y],eye_z_m=z,pitch_deg=pitch,yaw_deg=yaw,fov_h_deg=fov)
            sightline(k,meta,TARGETS)
            with self.assertRaises(ValueError):
                sightline(k,dict(meta,yaw_deg=-yaw),TARGETS)

    def test_jamb_and_socket_registration(self):
        doc=plan(survey())
        m=Linden(doc)
        p=m.feature["polygon"]
        box=corners(p,doc["centroid"])
        self.assertAlmostEqual(box[1][0]-box[0][0],2100,places=3)
        self.assertAlmostEqual(box[1][1]-box[0][1],1600,places=3)
        doc["walls"][4]["windows"][0]["x"]-=.013
        with self.assertRaises(ValueError):
            Linden(doc)

    def test_rail_returns_and_reveals_extrude_on_local_normal(self):
        m=Linden(plan(survey()))
        for i,w in enumerate(m.rows):
            m.begin(i,"sample")
            idx=len(m.points)
            m.board(1.7,3.75,.516,.033,.036,1.041,"Zinc",(.2,.2,.2))
            for j in range(4):
                front,back=m.points[idx+j+4],m.points[idx+j]
                self.assertAlmostEqual(dot(sub(front,back)[:2],w["axis"]),0.,places=5)
                self.assertAlmostEqual(dot(sub(front,back)[:2],w["normal"]),1.041,places=5)
                self.assertAlmostEqual(dist(front,m.p(1.7,3.75,1.0365)),(.0165**2+.018**2)**.5,places=5)

    def test_glass_does_not_jump_between_skewed_walls(self):
        model=masonry(plan(survey()))
        panes=register(model)
        self.assertEqual(len(panes),31)
        self.assertEqual(sum(map(len,panes.values())),88)
        for group in panes.values():
            for pane in group:
                self.assertEqual(locate(panes,pane.at(.51,.29)),(pane,.51,.29))

    def test_hip_and_wing(self):
        model=assemble(plan(survey()))
        for wing in (False,True):
            knots,p,q=field(model,wing)
            self.assertEqual(len(set(knots)),4)
            self.assertEqual(p[2],q[2])
            ridge=model.plot["parts"][int(wing)]["ridge_m"]
            # Ridge tiles lap the pitched sheets. The cap crest stands a few
            # centimetres above the nominal ridge, including its bedding.
            self.assertLess(p[2],ridge)
            self.assertAlmostEqual(p[2]+.034+.109,ridge,delta=.03)
            self.assertTrue(all(k[2]<p[2] for k in knots))
            self.assertEqual(dist(p,q)>8,wing)
        self.assertEqual(len([label for label in model.tags if "/tiling/" in label]),6)
