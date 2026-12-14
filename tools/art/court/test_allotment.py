"""Terrain, fittings and game camera invariants for the two worked plots."""
from math import hypot
import unittest
import numpy as np
from allotment_survey import cells,surface,inside
from allotment_form import build
from allotment_check import validate_counts,camera,POSES
from allotment_relief import relief


def plots():
    return [{"address":"greybox_01/garden_e1","gate":[560,460],"plot":"E1",
             "bed":[[560,453],[574,452],[575,466],[560,467]],
             "yard":[[546,464],[558,464],[558,480],[546,480]],
             "trees":[(567.47,463.63)],"crop":"garden_plot"},
            {"address":"greybox_01/garden_e2","gate":[564,500],"plot":"E2",
             "bed":[[566,490],[574,489],[574,505],[567,506]],
             "yard":[[544,490],[564,490],[564,512],[544,512]],
             "trees":[(572.5,495.5)],"crop":"veg_brassica",
             "stack":[[564,500],[568,500],[568,502],[564,502]]}]


class Allotments(unittest.TestCase):
    def test_surface_matches_trace_heights(self):
        a,b=(cells(p["bed"]) for p in plots())
        self.assertEqual((len(a),len(b)),(49,32))
        self.assertAlmostEqual(surface(a,571.5,454.54),.229536,4)
        self.assertAlmostEqual(surface(b,570.46,493.64),.304883,4)
        self.assertEqual(surface(a,546.,471.),0)
        self.assertEqual(surface(b,560.,505.),0)
        for k in (a,b):
            for i,j in k:
                x,y=2*i,2*j
                self.assertAlmostEqual(surface(k,x+1,y+1),(surface(k,x,y)+surface(k,x+2,y+2))*.5)

    def test_crop_follows_address_and_clears_hard_features(self):
        house,shop=plots()
        m=build(shop)
        self.assertEqual(m.sites,build(shop).sites)
        self.assertEqual((len(m.sites),sum(cut for x,y,z,cut in m.sites)),(137,29))
        self.assertFalse(build(house).sites)
        for x,y,z,cut in m.sites:
            self.assertTrue(inside(shop["bed"],x,y))
            self.assertGreater(hypot(x-572.5,y-495.5),.91)
            self.assertTrue(x>=568.4 or not 499.6<y<502.4)
            self.assertGreaterEqual(abs(y-497.5),.644)
            self.assertAlmostEqual(z,m.soil(x,y)[0])

    def test_visible_points_only_and_consistent_uvs(self):
        for rec in plots():
            m=build(rec)
            self.assertEqual({i for ids,*_ in m.faces for i in ids},set(range(len(m.points))))
            self.assertEqual(set(m.charts),{i for ids,j,*_ in m.faces if m.slots[j]=="Savoy" for i in ids})
            self.assertTrue(all(0.<a<1 and 0.<b<1 for a,b in m.charts.values()))
            self.assertTrue(all(0<=p[3]<=1 for p in m.paint.values()))
            self.assertTrue(np.isfinite(np.array(m.points)).all())
            self.assertIn("Ballast",m.slots)
            self.assertIn("Dug",m.slots)

    def test_leaf_maps(self):
        maps=relief(128)
        normals=maps["Curl"]*2.-1.
        np.testing.assert_allclose(np.linalg.norm(normals,axis=2),1)
        self.assertTrue(np.all(normals[:,:,2]>0))
        mask=maps["Veins"][:,:,1]
        self.assertTrue(.57<mask.mean()<.9)
        self.assertTrue(mask[:,64].all())

    def test_checks_reject_missed_bed_or_unstable_return(self):
        self.assertEqual(len(POSES),20)
        for k,c in [("shop40",dict(full=90000,E2bed=900,E2yard=67000)),
                    ("door",dict(full=95000)),("repeat",dict(full=47000,again=17.))]:
            with self.assertRaises(ValueError):
                validate_counts(k,c)

    def test_matching_errors_do_not_validate_a_wrong_camera(self):
        c=dict(output_size=[1920,1080],screen_percentage=100,scalability_level=2,
               dynamic_resolution_mode=0,frozen=False,light_preset="overcast",ev100=11.86,
               pitch_deg=-42.1778,yaw_deg=36.,roll_deg=0.,fov_h_deg=50.,
               eye_sim_m=[520.283325,488.949676],eye_world_cm=[52028.3325,-48894.9676,4010],eye_z_m=40.1)
        camera("game40",c,c)
        with self.assertRaises(AssertionError):
            camera("shop40",c,c)
