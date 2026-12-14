"""Survey and geometry regressions for the two outer plots. No Blender required."""
import unittest
import numpy as np

from home_plan import Plan,KEYS,CHART
from home_roofs import assemble
from home_check import drawn,check_camera
from home_walls import cuts


class TestHomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes=[assemble(k) for k in KEYS]

    def test_access_matches_original_cells(self):
        for m,centre in zip(self.meshes,((448.5,569.5),(562.,540.))):
            p=m.plan
            self.assertEqual(p.centre,centre)
            for e in p.entry:
                s=e["side"]
                opening,=[o for o in p.walls[s] if o.cell]
                point=p.point(s,opening.mid,opening.sill)
                i=0 if s in "NS" else 1
                self.assertEqual(e["kind"],opening.kind)
                self.assertEqual(opening.cell,tuple(e["cell"]))
                self.assertEqual(point[i]+p.centre[i],opening.cell[i]*2+1)
                self.assertEqual(abs(point[1-i]),p.half[1-i])
            with self.assertRaises(ValueError):
                bad=Plan(p.key)
                bad.pipes["S"]=[bad.walls["S"][0].mid]
                bad.check()

    def test_wall_fittings_under_cover(self):
        for m in self.meshes:
            half=m.plan.half[1]
            # The narrow strip from the gutter mouth outward lies outside the roof.
            indices={i for ids,_,_,side,_ in m.faces if side for i in ids if abs(m.points[i][1])<=half+.34}
            height=m.plan.ridge-.114
            gap=min(height-abs(m.points[i][1])*m.plan.pitch-m.points[i][2] for i in indices)
            self.assertGreater(gap,.04,m.plan.key)

    def test_envelope_and_faces(self):
        for m in self.meshes:
            points=np.asarray(m.points)
            self.assertAlmostEqual(points[:,2].min(),0)
            self.assertTrue((np.abs(points[:,:2]).max(axis=0)<np.array(m.plan.half)+2).all())
            self.assertTrue((np.abs(points[:,:2]).max(axis=0)>=np.array(m.plan.half)).all())
            self.assertLessEqual(len(m.slots),10)
            tris=np.array([(face[0],face[i],face[i+1]) for face,*_ in m.faces for i in range(1,len(face)-1)])
            self.assertEqual(len(tris),sum(m.tags.values()))
            area=np.cross(points[tris[:,1]]-points[tris[:,0]],points[tris[:,2]]-points[tris[:,0]])
            self.assertGreater(np.linalg.norm(area,axis=1).min(),1e-9)

    def test_distinct_openings_and_drainage_charts(self):
        for m,count in zip(self.meshes,(10,7)):
            self.assertEqual(len(m.instances),count)
            for ids,slot,_,side,number in m.faces:
                self.assertEqual(m.slots[slot]=="Glass",number>0)
                if not side:
                    continue
                idx=CHART.index(side)
                for i in ids:
                    u,v=m.uv_chart(m.points[i],side)
                    self.assertEqual(int(u*2)+2*int(v*2),idx)
            self.assertEqual(list(cuts(0,5,[(3,4),(1,2)])),[(0,1),(2,3),(4,5)])
            self.assertEqual(list(cuts(0,1,[(0,3)])),[])

    def test_face_specific_materials(self):
        house,barn=self.meshes
        self.assertTrue({"Tile","Paint","Render"}.issubset(house.slots))
        self.assertTrue({"Sheet","Brick","Ash"}.issubset(barn.slots))
        self.assertGreater(house.tags["E/porch"],100)
        self.assertGreater(barn.tags["W/big_door/0"],500)
        self.assertGreater(barn.tags["N/trestle"],100)

    def test_draw_log_rejects_fallback_and_omitted_building(self):
        def row(key,draw):
            return f"Map view: building {key} (house, 1 floors, state 0): {draw}\n"
        a="".join(row(k,"run-20 model") for k in KEYS)
        b="".join(row(k,"6 windows, 4 entrances") for k in KEYS)
        self.assertEqual(drawn(a,False,set(KEYS)),2)
        self.assertEqual(drawn(b,True,set(KEYS)),0)
        for text in (a+a,b,row(KEYS[0],"run-20 model")):
            with self.assertRaises(ValueError):
                drawn(text,False,set(KEYS))

    def test_camera_comparison_includes_world_coordinates(self):
        pose=dict(eye_sim_m=[483.758,596.069],eye_world_cm=[48375.8,-59606.9,4031.838],
                  eye_z_m=40.31838,yaw_deg=143,pitch_deg=-42.1778,roll_deg=0,fov_h_deg=50,
                  height_above_ground_m=40.21838,screen_percentage=100,output_size=[1920,1080],
                  frozen=False,scalability_level=2,dynamic_resolution_mode=0,light_preset="overcast",ev100=11.45)
        check_camera(pose,pose,"cottage40")
        for wrong in (dict(frozen=True),dict(ev100=11.32),dict(eye_world_cm=[48376.,-59606.9,4031.838])):
            with self.assertRaises(ValueError):
                check_camera(pose,{**pose,**wrong},"cottage40")
