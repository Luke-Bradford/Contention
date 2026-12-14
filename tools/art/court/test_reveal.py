"""Independent checks for the material-only trial and the three-camera window study."""
import unittest,re
from math import radians,sin,cos
import numpy as np
from linden_density import project
from reveal_battle import HERE,POSES,TARGETS,points,sample,diff
from rose_battle import sightline
from reveal_project import check_binding


def cameras():
    script=(HERE/"reveal.ps1").read_text()
    rows=script.split("$poses=[ordered]@{")[1].split("}")[0]
    data={}
    for k,line in re.findall(r'(\w+)="([-\d. ]+)"',rows):
        if k.startswith("game"):
            data[k]=line
        else:
            x,y,z,pitch,yaw,f=map(float,line.split())
            data[k]=dict(eye_sim_m=[x,y],eye_world_cm=[100*x,-100*y,100*z],eye_z_m=z,
                         pitch_deg=pitch,yaw_deg=yaw,roll_deg=0,fov_h_deg=f,fov_axis="horizontal",
                         output_size=[1920,1080])
    return data


class TestReveal(unittest.TestCase):
    def test_only_two_replacements(self):
        base=dict(asset="house_5",nanite=True,triangles=7123,min_cm=[1,2,3],max_cm=[4,5,6],
                  slots=["Lime","Zinc","Glass"],materials=["a","b","c"])
        root="/Game/Bench/Field/Reveal/"
        revised=dict(base,materials=[root+"a","b",root+"c"])
        check_binding(base,revised)
        for bad in (dict(revised,triangles=7041),dict(revised,nanite=False),
                    dict(revised,min_cm=[2,2,3]),dict(revised,materials=[root+"a","b","c"]),
                    dict(revised,materials=[root+"a","d",root+"c"])):
            with self.assertRaises(ValueError):
                check_binding(base,bad)

    def test_matched_angles(self):
        cams=cameras()
        self.assertEqual(tuple(cams),POSES)
        self.assertEqual(cams["face"],cams["repeat"])
        for k,c in cams.items():
            if k.startswith("game"):
                self.assertEqual(c,"538 530 36")
                continue
            if k.endswith("Sun"):
                self.assertEqual(c,cams["west" if k=="frontSun" else k[:-3]])
            sightline(k,c,TARGETS)
        self.assertLess(cams["south"]["yaw_deg"],cams["face"]["yaw_deg"])
        self.assertLess(cams["face"]["yaw_deg"],cams["north"]["yaw_deg"])

    def test_perf_matches_gallery(self):
        from reveal_perf import POSES as timing
        script=(HERE/"reveal_perf.ps1").read_text()
        source=(HERE/"reveal.ps1").read_text()
        self.assertEqual(timing,("game40","game90","game150","face"))
        self.assertIn("Contention.CameraMatch "+re.search('face="([^"]+)"',source)[1],script)
        self.assertIn("Contention.CameraLook "+cameras()["game40"],script)
        self.assertIn("-MaxFps 0",script)
        self.assertNotIn("=Shot",script)
        self.assertNotIn("-ShotNames",script)

    def test_sampling_plane(self):
        angle=radians(23.1985905)
        wall=dict(origin=[531,538],axis=[-sin(angle),-cos(angle)],normal=[-cos(angle),sin(angle)])
        doc=dict(walls=[None]*4+[wall],centroid=[0.,0.])
        opening=dict(wall=4,width=1.79,x=3.933,sill=.96,lights=4)
        pts=points(doc,dict(openings={"67":opening}))
        self.assertEqual(pts.shape,(39,108,3))
        self.assertGreater(np.min(pts[:,:,2]),1.5)
        self.assertLess(np.max(pts[:,:,2]),1.85)
        np.testing.assert_allclose((pts[:,:,:2]-wall["origin"])@wall["normal"],-.231)
        yy,xx=np.indices((1080,1920),dtype=np.int16)
        indices=np.stack((xx,yy),axis=-1)
        for k in ("face","north","south","repeat"):
            cam=cameras()[k]
            observed=sample(indices,pts,cam)
            for idx in ((0,0),(10,55),(38,107)):
                np.testing.assert_equal(observed[idx],np.floor(project(cam,pts[idx])))
        with self.assertRaises(ValueError):
            sample(indices,pts,dict(cam,yaw_deg=110.))
        with self.assertRaises(ValueError):
            sample(indices,pts,dict(cam,roll_deg=4.))

    def test_unsigned_residuals(self):
        a=np.array([[[0,0,255],[0,0,21]]],dtype=np.uint8)
        b=np.zeros_like(a)
        self.assertEqual(diff(a,b),diff(b,a))
        self.assertEqual(diff(a,b),dict(mean=138.,changed=1))
        self.assertEqual(diff(a,a),dict(mean=0.,changed=0))


if __name__=="__main__":
    unittest.main()
