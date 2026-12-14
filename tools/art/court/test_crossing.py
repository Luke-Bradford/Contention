"""Checks for persistent surface variations and moving Battle views."""
import unittest
from unittest.mock import patch
import numpy as np
from crossing_bake import panel
import crossing_check as still
import crossing_gallery as page
import crossing_motion as motion


class Surface(unittest.TestCase):
    def test_order_independent(self):
        one=panel(60,128)
        two=panel(875,128)
        np.testing.assert_array_equal(one,panel(60,128))
        self.assertGreater(np.abs(one.astype(int)-two).mean(),4)
        for img in (one,two):
            self.assertEqual(img.shape,(512,128,4))
            self.assertFalse(np.any(img[[0,-1],:,3]))
            self.assertFalse(np.any(img[:,[0,-1],3]))
            self.assertEqual(img[256,64,3],255)
            self.assertGreater(img[100:400,50:80,0].std(),13)

    def test_repairs_leave_verges(self):
        old=panel(875,128)
        with patch("crossing_bake.PATCHES",{875:[]}):
            new=panel(875,128)
        np.testing.assert_array_equal(old[:,:,2:],new[:,:,2:])
        self.assertGreater(np.any(old!=new,axis=2).sum(),800)
        np.testing.assert_array_equal(old[:,:27],new[:,:27])


def view():
    return dict(eye_sim_m=[503,49.5],eye_z_m=1.21,pitch_deg=-3.2,yaw_deg=-88,roll_deg=0,fov_h_deg=61,
                height_above_ground_m=1.11,frozen=True,light_preset="overcast",ev100=11.86,
                output_size=[1920,1080],screen_percentage=100,dynamic_resolution_mode=0,scalability_level=2)


class Views(unittest.TestCase):
    def test_bad_camera(self):
        still.camera("heel",view(),"Cloud")
        for k,v in dict(screen_percentage=67,light_preset="lowsun",frozen=False,height_above_ground_m=-.01).items():
            with self.assertRaises(ValueError):still.camera("heel",{**view(),k:v},"Cloud")
        with self.assertRaises(AssertionError):still.camera("heel",{**view(),"yaw_deg":-87},"Cloud")

    def test_game_height(self):
        a={**view(),"eye_sim_m":[502,15.851777],"eye_z_m":40.1,"height_above_ground_m":40,
           "frozen":False,"pitch_deg":-42.177795,"yaw_deg":-90,"fov_h_deg":50}
        still.camera("adc40",a,"Tint",a)
        with self.assertRaises(AssertionError):still.camera("adc40",a,"Tint",{**a,"eye_z_m":41.6})

    def test_tint_on_target(self):
        a=np.zeros((620,1000,3),np.uint8)
        b=a.copy()
        b[540:554,810:820,2]=31
        self.assertEqual(still.team_sample("adc90",a,b),dict(changed=140,median=31))
        with self.assertRaises(ValueError):still.team_sample("adc90",b,a)
        with self.assertRaises(ValueError):still.team_sample("edp90",b,a)

    def test_frame_order_and_wrap(self):
        tags={key:"Crossing_"+key+"_"+"a"*32 for key in ("heel","path")}
        lines=[]
        for key,n in zip(tags,(622,889)):
            lines.append(f"[{n}]LogContention: Display: -ContentionAt 63.0 s: Contention.CaptureBurst 120 {tags[key]}")
            lines.extend(f'[{(n+i)%1000:3}]LogCore: Display: Tracing Screenshot "frame_{i:02}" taken with size: 1920 x 1080'
                         for i in range(120))
        log="\n".join(lines)
        motion.timing(log,"Boots",tags)
        for wrong in ("\n".join(lines[:-1]),log.replace("frame_02","frame_03"),log.replace("889","890"),
                      log.replace(tags["path"],tags["heel"])):
            with self.assertRaises(ValueError):motion.timing(wrong,"Boots",tags)

    def test_stale_movies(self):
        with patch("crossing_motion.digest",return_value="new"),patch("crossing_motion.read",return_value={"stills":"old"}):
            with self.assertRaisesRegex(ValueError,"Stale"):motion.process({})

    def test_one_copy(self):
        rows=[dict(name=n) for n in ("Infantry targets","Squad uniforms","Boots and knees","Moving infantry","Three transports")]
        cards=[dict(name=n) for n in page.TITLES]
        for _ in range(2):page.place(rows,cards)
        self.assertEqual([r["name"] for r in rows],["Infantry targets","Squad uniforms",*page.TITLES,"Boots and knees","Three transports"])
        self.assertEqual(set(still.FOCUS),{k for pair in list(still.PAIRS.values())[1:] for k in pair})
        self.assertEqual(set(page.PEOPLE.values()),{k for pair in still.PAIRS.values() for k in pair})
