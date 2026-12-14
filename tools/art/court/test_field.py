"""CPU checks for the map contract, seeded variation and camera alignment."""
import unittest
import numpy as np

from field_check import ROOT,SLOTS,camera,assignments
from field_kit import COUNTS,stable_hash
from field_snapshot import TRIAL,independent
from roof_kit import SELECTION,covering


class TestField(unittest.TestCase):
    def test_current_plan_has_six_distinct_placements(self):
        self.assertEqual(assignments(ROOT/"data/maps/greybox_01"),SLOTS)
        self.assertEqual(sum(COUNTS.values()),8)
        for kind in ("garage","privy"):
            self.assertEqual({v for key,v in SLOTS.items() if key.startswith(kind+"_")},{1,2})

    def test_two_garages_would_collide_with_only_two_choices(self):
        values=[stable_hash(key,244) for key in ("garage_w1","garage_e1")]
        self.assertEqual(values,[1927569671,3578778613])
        self.assertEqual([v%2 for v in values],[1,1])
        self.assertEqual([v%3 for v in values],[2,1])

    def test_pans_are_grouped_reproducible_and_not_flat(self):
        batches=[]
        for name in SELECTION:
            pans=list(covering(name))
            self.assertEqual(len(pans),2398*8)
            self.assertEqual(pans,list(covering(name)))
            quad=np.array([q for q,_ in pans])
            cp=np.cross(quad[:,1]-quad[:,0],quad[:,2]-quad[:,0])
            self.assertGreater(np.linalg.norm(cp,axis=1).min(),.0001)
            self.assertGreater(cp.reshape(-1,8,3)[:,:4,2].min(),0)
            self.assertLess(quad[:,:,2].max(),9)
            shades=np.array([s for _,s in pans]).reshape(-1,8,3)
            self.assertTrue((shades==shades[:,0:1,:]).all())
            batches.append(shades[:,0,:])
        self.assertFalse(np.allclose(*batches))
        with self.assertRaises(ValueError):
            next(covering("Unknown"))

    def test_unreal_cameras_reject_angle_or_exposure_change(self):
        view=dict(eye_sim_m=[500.83,508.11],eye_world_cm=[50083,-50811,4010],
                  eye_z_m=40.1,pitch_deg=-42.1778,yaw_deg=106,roll_deg=0,fov_h_deg=50,
                  height_above_ground_m=40,output_size=[1920,1080],ev100=12,light_preset="lowsun",
                  screen_percentage=100,scalability_level=2,dynamic_resolution_mode=0,frozen=False)
        camera(view,dict(view,eye_z_m=40.100001),"40")
        for key,value in (("ev100",13),("pitch_deg",-43),("frozen",True),("light_preset","day")):
            with self.assertRaises(ValueError):
                camera({**view,key:value},view,"40")

    def test_source_paths_are_never_trial_targets(self):
        self.assertEqual(independent(TRIAL/"Content"),TRIAL/"Content")
        for path in (ROOT/"Content",TRIAL/".."/"Content"):
            with self.assertRaises(RuntimeError):
                independent(path)
