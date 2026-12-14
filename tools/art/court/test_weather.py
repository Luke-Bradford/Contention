"""CPU-only regression tests for the exterior bake and damage comparison."""
import unittest
import numpy as np

from wall_weather import panel,bake
from weather_check import steps
from damage_check import assess,projected_sites
from field_check import camera


class TestDrainage(unittest.TestCase):
    def setUp(self):
        self.wall=dict(index=2,span=12.,height=9.,top=[[0,6.],[12,6.]],normal=[0.,1.],
                       pipes=[2.74],uv=[[688/2048,8/2048],[1012/2048,500/2048]],
                       windows=[dict(kind="window",x=x,width=1.11,sill=3.82,head=4.97)
                                for x in (1.534,4.425,7.389,10.461)])

    def test_regions_keep_their_identity(self):
        a,b=panel(self.wall,"Loft",scale=1)
        c,d=panel({**self.wall,"windows":self.wall["windows"][::-1]},"Loft",scale=1)
        np.testing.assert_array_equal(a,c)
        np.testing.assert_array_equal(b,d)
        other=panel(self.wall,"Loft","greybox_01/separate_address",scale=1)
        self.assertGreater(np.mean(np.abs(a[:,:,0].astype(float)-other[0][:,:,0])),7.)
        self.assertTrue(np.array_equal(a[:,:,2],other[0][:,:,2]))

    def test_sills_emit_local_streaks(self):
        full=panel(self.wall,"Granary",scale=1)[0]
        vacant=panel({**self.wall,"windows":[]}, "Granary",scale=1)[0]
        delta=full[:,:,0].astype(float)-vacant[:,:,0]
        # A faint line also follows the head and jambs up to z=4.97 m. Above
        # the header the contribution should decay to the quantisation floor.
        z=9*(1-(np.arange(delta.shape[0])+.5-8)/492)
        self.assertLessEqual(np.max(np.abs(delta[z>5.48])),1.)
        self.assertGreater(np.max(delta[297:337]),40.)
        self.assertEqual(np.max(delta[:,165:173]),0.)

    def test_invalid_atlas_is_refused(self):
        bad={**self.wall,"index":4}
        with self.assertRaises(AssertionError):
            bake({"walls":[bad]},"Loft")
        with self.assertRaises(ValueError):
            bake({"walls":[self.wall,self.wall]},"Loft")

    def test_seam_measurement_detects_the_room_box(self):
        old=np.zeros((1024,2048,3),np.uint8)
        old[343:,:,:]=220
        self.assertTrue(np.all(steps(old,self.wall)>.7))
        old[343:,:,:]=0
        self.assertTrue(np.all(steps(old,self.wall)==0))


class TestStateProof(unittest.TestCase):
    def test_projection_agrees_with_map_handedness(self):
        pose=dict(eye_world_cm=[49294,-47366,190.5],pitch_deg=-2,yaw_deg=90,roll_deg=0,fov_h_deg=96)
        self.assertEqual(projected_sites(pose),[(413,582),(1412,582),(960,582)])
        with self.assertRaises(ValueError):
            projected_sites(dict(pose,yaw_deg=-90))
        with self.assertRaises(ValueError):
            projected_sites(dict(pose,roll_deg=3))

    def test_cloudy_view_has_locked_exposure(self):
        pose=dict(eye_world_cm=[49294,-47366,190.5],pitch_deg=-2,yaw_deg=90,roll_deg=0,fov_h_deg=96,
                  eye_sim_m=[492.94,473.66],eye_z_m=1.905,height_above_ground_m=1.805,output_size=[1920,1080],
                  screen_percentage=100,ev100=11.850000381,light_preset="overcast",scalability_level=2,
                  dynamic_resolution_mode=0,frozen=True)
        camera(pose,pose,"wall","overcast")
        white=dict(pose,ev100=8)
        with self.assertRaises(ValueError):
            camera(white,white,"wall","overcast")

    def test_neighbour_and_restoration_are_checked(self):
        blank=np.zeros((1080,1920,3),np.uint8)
        light=blank.copy()
        light[440:569,360:455]=60
        light[411:644,1330:1400]=90
        deep=light.copy()
        deep[360:672,1240:1640]=170
        rows=dict(whole=blank,chipped=light,open=deep,back=light,restore=blank)
        assess(rows)
        for broken in (dict(restore=deep),dict(back=deep),dict(open=light),dict(chipped=blank)):
            with self.assertRaises(ValueError):
                assess({**rows,**broken})
        deep[200:600,800:960]=90
        with self.assertRaises(ValueError):
            assess(rows)
