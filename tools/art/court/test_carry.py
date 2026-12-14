"""Pack silhouette, roster, camera and review regressions."""
import unittest
from copy import deepcopy
from collections import Counter
import numpy as np
from carry_shapes import build,old,TAGS
from carry_check import CLIPS,movement,PROFILE,VIEWS,EARLY,field
from carry_distance import project,sample
from current_infantry import replace,CURRENT,OLD


class CarryTests(unittest.TestCase):
    def test_profiles(self):
        for team in ("adc","edp"):
            last=None
            for level in range(3):
                model=build(team,level)
                points=np.asarray(model.points)
                self.assertTrue(np.isfinite(points).all())
                x,y,z=np.ptp(points,axis=0)
                if team=="adc":
                    self.assertGreater(z,260.)
                    self.assertLess(x,120.)
                    self.assertLess(points[:,0].max(),-90.)
                else:
                    self.assertGreater(x,425.)
                    self.assertLess(z,132.)
                    self.assertGreater(points[:,0].max(),207.)
                    self.assertLess(points[:,0].min(),-209.)
                self.assertLess(len(model.faces),(1800,420,60)[level])
                if last is not None:
                    self.assertLess(len(model.faces),last)
                last=len(model.faces)
                self.assertTrue(set(model.labels).union(old(team,level).values())<=set(TAGS))
        for args in (("edp",3),("adc",-1),("none",0)):
            with self.assertRaises(ValueError):
                build(*args)

    def test_closed_parts(self):
        for team in ("adc","edp"):
            for level in range(3):
                m=build(team,level)
                faces=[tuple(face) for face,_,_ in m.faces]
                edges=Counter((a,b) for f in faces for a,b in zip(f,f[1:]+f[:1]))
                for (a,b),n in edges.items():
                    self.assertNotEqual(a,b)
                    self.assertEqual(n,1)
                    self.assertEqual(edges[b,a],1)
                a,b,c=np.asarray(m.points)[faces].transpose(1,0,2)
                self.assertGreater(float(np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1))),0.)

    def test_uv_precision(self):
        for i,value in enumerate(TAGS.values()):
            flipped=float(np.float16(1.-value))
            self.assertGreater(flipped,.83)
            self.assertEqual(round((.975-flipped)/.015),i)

    def test_motion(self):
        row={k:{name:dict(frames=n,contact=0,joints=[]) for name,n in CLIPS.items()}
             for k in ("bedroll","drybag","base")}
        movement("adc",row)
        with self.assertRaises(ValueError):
            movement("edp",row)
        for field,value in [("contact",1),("frames",44),("joints",["calf_r"])]:
            bad=deepcopy(row)
            bad["base"]["Run"][field]=value
            with self.assertRaises(ValueError):
                movement("adc",bad)

    def test_projection(self):
        opts=dict(output_size=[1920,1080],fov_axis="horizontal",eye_world_cm=[12,32,50],
                  pitch_deg=0.,yaw_deg=90.,roll_deg=0.,fov_h_deg=90.)
        np.testing.assert_allclose(project([12,42,50],opts),[960,540])
        np.testing.assert_allclose(project([11,42,51],opts),[1056,444])
        with self.assertRaises(ValueError):
            project([12,30,50],opts)
        anchors={f"{team}/{n}":[12+sign*(n+1)*.12,42,50]
                 for n in range(3) for team,sign in [("adc",1),("edp",-1)]}
        img=np.zeros((1080,1920,3),np.uint8)
        img[:,:960]=140
        img[:,960:]=70
        for h in [40,90]:
            self.assertEqual(sample(img,opts,h,anchors)["edge_gap"],70.)
        opts["roll_deg"]=1.
        with self.assertRaises(ValueError):
            project([12,42,50],opts)

    def test_new_formation(self):
        self.assertEqual(list(EARLY),list(field.EARLY))
        self.assertTrue(set(field.FIELD.values())<=set(EARLY))
        for key,spec in EARLY.items():
            if key in ("edpNear","edpSide","edpPass"):
                self.assertEqual(len(spec.split()),6)
                self.assertNotEqual(spec,field.EARLY[key])
            else:
                self.assertEqual(spec,field.EARLY[key])

    def test_review(self):
        self.assertEqual(len(PROFILE),8)
        self.assertTrue(set(PROFILE.values())<=set(VIEWS))
        rows=[dict(name=n) for n in OLD]+[dict(name="Uniforms in Battle")]
        content=dict(review=dict(units=rows))
        incoming=[dict(name=n,views={"test":"a"},installed={"test":"b"}) for n in CURRENT]
        for _ in range(2):
            replace(content,incoming)
            self.assertEqual(tuple(r["name"] for r in rows),CURRENT+("Uniforms in Battle",))
        self.assertIn("Pack shapes",CURRENT)
        with self.assertRaises(ValueError):
            replace(content,incoming[:-1])
