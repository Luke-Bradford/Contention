"""Check the real camera contract and test grey-card readings against known synthetic values."""
import unittest
import numpy as np
from day_measure import metering
from day_check import camera,shot,SCENES,LIGHTS,LOOKS


class Daylight(unittest.TestCase):
    def setUp(self):
        self.pre={c:np.ones((450,940),np.float32) for c in "RGB"}
        self.base={c:np.zeros((450,940),np.float32) for c in "RGB"}
        for c in "RGB":
            for x in (222,718):
                self.base[c][200:280,x-40:x+40]=.18
                self.pre[c][200:280,x-40:x+40]=.42 if x<470 else .14

    def test_meter(self):
        data=metering(self.pre,self.base)
        self.assertAlmostEqual(data["ratio"],3,places=5)
        self.assertAlmostEqual(data["open"][1],1)
        for arr in self.pre.values():
            arr*=.73
        self.assertAlmostEqual(metering(self.pre,self.base)["ratio"],3,places=5)

    def test_obstruction_and_resolution(self):
        with self.assertRaises(ValueError):
            metering({c:v[::2] for c,v in self.pre.items()},self.base)
        self.base["R"][233:247,200:245]=0
        with self.assertRaises(ValueError):
            metering(self.pre,self.base)
        with self.assertRaises(ValueError):
            metering(self.pre,{c:np.zeros_like(v) for c,v in self.base.items()})

    def test_live_cameras(self):
        a=dict(eye_sim_m=[0,0],eye_world_cm=[0,0,4000],eye_z_m=40,pitch_deg=-42.1778,
               roll_deg=0,yaw_deg=-104,fov_h_deg=50,scalability_level=3,output_size=[1920,1080],
               screen_percentage=100,dynamic_resolution_mode=0,frozen=False,ev100=11.37,light_preset="overcast")
        camera(a,a,"City","cloud","game40")
        for wrong in (dict(ev100=12),dict(frozen=True),dict(scalability_level=2),dict(light_preset="lowsun")):
            with self.assertRaises(ValueError):
                camera(a,dict(a,**wrong),"City","cloud","game40")
        with self.assertRaises(AssertionError):
            camera(a,dict(a,yaw_deg=-100),"City","cloud","game40")

    def test_two_skies_and_seven_cameras_per_scene(self):
        for scene in SCENES:
            names={shot(scene,l,p).name for l in LIGHTS for p in LOOKS[scene]["poses"]}
            self.assertEqual(len(names),14)
            self.assertEqual(sum("_game" in n for n in names),6)
            self.assertTrue(all(n.startswith(scene+"_") for n in names))

    def test_village_camera_above_sloping_ground(self):
        a=dict(eye_sim_m=[0,0],eye_world_cm=[0,0,15010],eye_z_m=150.1,pitch_deg=-52.78174,
               roll_deg=0,yaw_deg=36,fov_h_deg=50,scalability_level=3,output_size=[1920,1080],
               screen_percentage=100,dynamic_resolution_mode=0,frozen=False,ev100=12.2,
               light_preset="lowsun",height_above_ground_m=149.68333)
        camera(a,a,"Village","sun","game150")
        with self.assertRaises(AssertionError):
            camera(a,dict(a,height_above_ground_m=150),"Village","sun","game150")
