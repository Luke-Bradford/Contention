"""Geometry, deterministic branching, foliage mask and camera checks without UE."""
import unittest
import numpy as np

from pine_growth import Pine
from pine_needles import needles
from grove_project import MODELS,SPECIAL
from grove_check import POSES,VERGE,check_camera,yard_picks,portrait_pose,PAIRS


class TestGrove(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pines=[Pine(i,h,-.2) for i,h in enumerate((18.384,20.3174,22.249))]

    def test_deterministic_and_distinct_crowns(self):
        p=Pine(2,22.249,-.2)
        np.testing.assert_array_equal(p.vertices,self.pines[2].vertices)
        self.assertEqual(len({q.base for q in self.pines}),3)
        self.assertEqual(["leader" in q.parts for q in self.pines],[False,False,True])
        for q in self.pines:
            self.assertEqual(q.parts["spray"],sum(q.sprays)*4)
            self.assertGreater(min(q.sprays),25)
            self.assertGreater(len(q.boughs),25)

    def test_ground_and_height(self):
        for q in self.pines:
            self.assertAlmostEqual(q.vertices[:,2].max(),q.height,places=5)
            self.assertAlmostEqual(q.vertices[:,2].min(),-.2,places=5)
            self.assertGreater(np.ptp(q.vertices[:,0]),5)
            self.assertLess(np.ptp(q.vertices[:,1]),7.5)
            self.assertEqual(len(q.normals),len(q.vertices))
            np.testing.assert_allclose(np.linalg.norm(q.normals,axis=1),1.,rtol=1e-5)
            self.assertEqual(sum(q.parts.values()),len(q.faces)*2)

    def test_static_sweep_respects_ground_and_tip(self):
        for q in self.pines:
            k=q.bend_weight()
            self.assertTrue(np.all(k[q.vertices[:,2]<1.5]==0))
            self.assertAlmostEqual(float(k.max()),1.)
            self.assertTrue(np.all(np.diff(k[np.argsort(q.vertices[:,2])])>=0))

    def test_yard_selection_is_independent_of_order(self):
        trees=[{"id":"tree_pine_"+k,"asset":"tree_pine_yard"} for k in ("w1","w3","e2","e4")]
        a=yard_picks({"trees":trees},244)
        self.assertEqual(a["tree_pine_e4"],[2,91.2])
        self.assertEqual(a["tree_pine_w3"],[2,76.2])
        self.assertEqual(a,yard_picks({"trees":trees[::-1]},244))
        self.assertEqual(set(k[0] for k in a.values()),{0,1,2})

    def test_no_atlas_bleed(self):
        for q in self.pines:
            patches=np.asarray(q.uv).reshape((-1,4,2))[np.asarray(q.indices)==1]
            self.assertTrue((patches>0).all() and (patches<1).all())
            self.assertFalse(np.any(np.ptp(np.floor(patches*2),axis=1)))

    def test_needle_coverage(self):
        images=[needles(k,512) for k in range(4)]
        self.assertEqual(len({a.tobytes() for a in images}),4)
        for a in images:
            self.assertLess(np.mean(a[:,:,0]>0),.68)
            self.assertGreater(np.mean(a[:,:,0]>0),.19)
            self.assertFalse(a[[0,-1],:,0].any() or a[:,[0,-1],0].any())

    def test_only_pine_names_and_named_views(self):
        self.assertEqual(MODELS,tuple("SM_tree_pine_"+str(i) for i in range(3)))
        self.assertEqual(len(SPECIAL),3)
        self.assertTrue(set(VERGE)<set(POSES))
        self.assertEqual(len(set(POSES)),37)
        self.assertEqual(len(set(k.lower() for k in POSES)),len(POSES))

    def test_matched_cameras_around_the_repeated_tree(self):
        self.assertEqual(len(set(PAIRS)),10)
        self.assertFalse(set(PAIRS)&set(POSES))
        for side in ("north","east"):
            cameras=[]
            for row in ({"at":[448.5,580.5],"height_m":14.5},{"at":[560.5,584.5],"height_m":15.5}):
                p=np.array(portrait_pose(row,side))
                p[:3]=(p[:3]-[*row["at"],.1])/row["height_m"]
                cameras.append(p)
            np.testing.assert_allclose(*cameras,atol=1e-6)

    def test_wood_game_camera_height(self):
        pose=dict(eye_sim_m=[247.336,666.043],eye_world_cm=[24733.6,-66604.3,4045.9],eye_z_m=40.459,
                  pitch_deg=-42.1778,yaw_deg=153,roll_deg=0,fov_h_deg=50,height_above_ground_m=40.359,
                  output_size=[1920,1080],screen_percentage=100,ev100=11.45,scalability_level=2,
                  light_preset="overcast",dynamic_resolution_mode=0,frozen=False)
        check_camera(pose,pose,"wood40")
        with self.assertRaises(ValueError):
            check_camera(pose,dict(pose,yaw_deg=144),"wood40")
        with self.assertRaises(AssertionError):
            wrong=dict(pose,eye_z_m=90.459)
            check_camera(wrong,wrong,"wood40")


if __name__=="__main__":
    unittest.main()
