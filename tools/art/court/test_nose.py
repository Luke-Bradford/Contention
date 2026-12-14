"""Guard the cab silhouette and each separately closed part across distance."""
import unittest
import numpy as np
from nose_form import make,Trim,FINISH,grille,lamps,mirror,fenders,bumper


class Exterior(unittest.TestCase):
    def test_winding(self):
        m=Trim(0)
        grille(m)
        m.validate()
        start,end=m.shells[0]
        m.tris[start:end]=[tuple(reversed(t)) for t in m.tris[start:end]]
        with self.assertRaisesRegex(ValueError,"Inward"):
            m.validate()

    def test_distance(self):
        previous=10000
        for level in range(3):
            m=make(level)
            self.assertEqual(set(m.parts),{"lamp","grille","mirror","bumper","fender"})
            self.assertLess(len(m.tris),previous)
            self.assertEqual(len(m.tris),sum(m.parts.values()))
            self.assertTrue({"glass","signal","mesh"}<=set(m.tags))
            previous=len(m.tris)
            for color,roughness,metal,tag in FINISH.values():
                self.assertTrue(1<=tag<=5 and all(0<=v<=1 for v in (*color,roughness,metal)))

    def test_body_limits(self):
        for part,args in ((lamps,[1]),(lamps,[-1]),(mirror,[1]),(mirror,[-1]),
                          (grille,[]),(bumper,[]),(fenders,[1,-1530]),(fenders,[-1,1690])):
            for level in range(3):
                m=Trim(level)
                part(m,*args)
                m.validate()
                q=np.asarray(m.points)
                if not level:
                    reference=np.array([q.min(0),q.max(0)])
                np.testing.assert_allclose([q.min(0),q.max(0)],reference,atol=32,rtol=0)
                if part is fenders:
                    # Conservative lower bound for the arc between adjacent rings.
                    # Rest envelope includes the tallest 548 mm tread block.
                    angle=(np.pi-.274)/[34,20,12][level]
                    radial=np.linalg.norm(q[:,[0,2]]-[args[1],524],axis=1)
                    self.assertGreater(radial.min()*np.cos(angle/2),570.)
                if part is mirror:
                    self.assertLess(abs(q[:,1]).max(),1302)


class Captures(unittest.TestCase):
    def test_finish_controls(self):
        from nose_check import check_paint
        pixels=np.zeros((1080,1920,3),np.uint8)
        for x,y,w,h,c in [(441,81,36,57,73),(884,464,90,47,32),(430,744,74,45,91),(405,495,77,56,141)]:
            pixels[y:y+h,x:x+w]=c
        self.assertEqual(check_paint(pixels),[73,32,91,141])
        for x,y,w,h in [(441,81,36,57),(884,464,90,47),(430,744,74,45)]:
            pale=pixels.copy()
            pale[y:y+h,x:x+w]=186
            with self.assertRaises(ValueError):check_paint(pale)
        pixels[495:551,405:482]=38
        with self.assertRaises(ValueError):check_paint(pixels)

    def test_detail_poses(self):
        from nose_check import VIEWS,validate_differences
        self.assertEqual(len({VIEWS[k] for k in ("close0","close1","close2","repeat")}),1)
        examples=dict(front=.29,mirror=.08,arch=.14,lamp=.47,middle=.033,far=.11,
                      repeat=.0002,repeatControl=.0003)
        validate_differences(examples)
        for key,value in (("front",0),("middle",0),("far",.98),("repeat",.24)):
            with self.assertRaises(ValueError):validate_differences({**examples,key:value})

    def test_game150(self):
        from nose_check import camera,VIEWS
        meta=dict(output_size=[1920,1080],screen_percentage=100,dynamic_resolution_mode=0,
                  scalability_level=2,fov_axis="horizontal",light_preset="overcast",frozen=False,
                  ev100=11.86,roll_deg=0.,height_above_ground_m=149.60811,pitch_deg=-52.781742,
                  yaw_deg=34.,eye_z_m=150.10,fov_h_deg=50.,eye_sim_m=[424.54645,564.70972])
        camera("game150",meta,VIEWS)
        with self.assertRaises(ValueError):
            camera("game150",{**meta,"eye_z_m":152.},VIEWS)

    def test_project_bonnets(self):
        from nose_check import bonnet_samples
        shop=dict(eye_world_cm=[50530,-50508,608],pitch_deg=-16.65,
                  yaw_deg=16.,fov_h_deg=63.)
        image=np.zeros((1080,1920,4),np.uint8)
        swatches=[[152,161,119],[168,161,113],[206,197,160]]
        for (i,j,r),colour in zip(((620,685,21),(1117,603,18),(1541,585,17)),swatches):
            image[j-r:j+r,i-r:i+r,:3]=colour
        self.assertEqual(bonnet_samples(image,shop),swatches)
        with self.assertRaises(ValueError):bonnet_samples(image[:550],shop)

    def test_independent_coats(self):
        from nose_check import validate_paint
        same=[[148,137,92],[146,136,91],[147,137,89]]
        varied=[[130,140,95],[146,134,90],[183,170,122]]
        validate_paint(same,varied)
        for i in (0,2):
            missing=varied.copy()
            missing[i]=same[i]
            with self.assertRaises(ValueError):validate_paint(same,missing)
        for row in ([[124,113,88],varied[1],varied[2]],
                    [varied[0],[162,147,120],varied[2]],varied[::-1],same):
            with self.assertRaises(ValueError):validate_paint(same,row)

    def test_card_views(self):
        from nose_check import VIEWS,NEAR,DETAILS,FAR
        shots=set()
        for views in (NEAR,DETAILS,FAR):
            self.assertEqual(len(views),len(set(views.values())))
            shots.update(views.values())
        self.assertEqual(shots,set(VIEWS)-{"close0","close1","close2","repeat"})

    def test_one_vehicle_section(self):
        from nose_check import install,OLD,TITLES
        from test_current_infantry import rows
        start=("Infantry targets","Individual kit")
        tail=("Light transport","Three tractors")
        data=dict(review=dict(units=rows(start+OLD+tail)))
        for _ in range(2):install(data,rows(TITLES))
        self.assertEqual(data["review"]["units"],rows(start+TITLES+tail))
        with self.assertRaises(ValueError):install(data,rows(TITLES[::-1]))
        data["review"]["units"].append(rows(TITLES)[0])
        with self.assertRaises(ValueError):install(data,rows(TITLES))


if __name__=="__main__":
    unittest.main()
