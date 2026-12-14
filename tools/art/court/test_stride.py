"""Boot topology, material selection, movement and review coverage."""
from collections import Counter
from copy import deepcopy
import unittest
import numpy as np
from stride_boot import build,TAGS
from stride_check import FITTING,FEET,VIEWS,prior,movement,CLIPS,attachments
from march_geometry import build as pack,SWATCH
from current_infantry import CURRENT


class StrideTests(unittest.TestCase):
    def test_shell(self):
        for t in ("adc","edp"):
            for side in (1,-1):
                for level in range(3):
                    m=build(t,side,level)
                    p=np.asarray(m.points)
                    self.assertTrue(np.isfinite(p).all())
                    self.assertTrue((p[:,0]*side>120.).all())
                    self.assertTrue(0<=p[:,2].min()<1.)
                    # Seven samples around the far rim miss the toe and heel extrema.
                    length=np.ptp(p[:,1])
                    self.assertAlmostEqual(length,(283.,283.,273.18046)[level],places=3)
                    self.assertLess(abs(length-283.)*2.06/90.,.25)
                    self.assertTrue(194<p[:,2].max()<210.)
                    self.assertEqual(Counter(m.materials),m.triangles)
                    w=np.asarray(m.influences)
                    self.assertEqual(w.shape,(len(p),3))
                    np.testing.assert_allclose(w.sum(1),1.)
                    self.assertTrue((w>=0).all())
                    self.assertTrue((w.max(0)>.95).all())
                    self.assertLess(len(m.faces),(2780,320,106)[level])
                    corners=[f for f,_,_ in m.faces]
                    edges=Counter((a,b) for f in corners for a,b in zip(f,f[1:]+f[:1]))
                    for (a,b),n in edges.items():
                        self.assertEqual(n,1)
                        self.assertEqual(edges[(b,a)],1)
                    a,b,c=p[corners].transpose(1,0,2)
                    self.assertGreater(np.min(np.linalg.norm(np.cross(b-a,c-a),axis=1)),.001)

    def test_rubber_meets_leather(self):
        for i in range(3):
            model=build("adc",1,i)
            vertices={k:set() for k in TAGS}
            for (f,_,_),key in zip(model.faces,model.materials,strict=True):
                vertices[key].update(f)
            self.assertFalse(vertices["outsole"]&vertices["leather"])
            for a,b in (("outsole","welt"),("welt","leather"),("leather","collar")):
                self.assertEqual(len(vertices[a]&vertices[b]),model.around)
            for k in ("lace","tread"):
                self.assertEqual(bool(vertices[k]),i==0)

    def test_uvs(self):
        for j,v in enumerate(TAGS.values()):
            tag=float(np.float16(1.-v))
            self.assertTrue(.788<tag<.800)
            self.assertEqual(round((.799-tag)*500.),j)
        for old in (.16,.214):
            self.assertFalse(.788<1.-old<.800)
        self.assertEqual(list(SWATCH).index("slate"),3)
        for level in range(3):
            for key in ("drybag","bedroll","wrap","pannier"):
                m=pack(key,level)
                tags=[set(m.labels[j] for j in f) for (f,_,_),kind in zip(m.faces,m.swatches,strict=True) if kind=="slate"]
                if key=="drybag":
                    self.assertGreater(len(tags),0)
                    self.assertTrue(all(t=={"sack"} for t in tags))
                else:
                    self.assertEqual(tags,[])

    def test_walk(self):
        rows={}
        for leg in "lr":
            series={k:dict(frames=n,growth_mm=8.,cross=[]) for k,n in CLIPS.items()}
            series["Walk"]["walk_cm"]=[-2.5]*45
            rows[leg]=dict(clips=series,rest_mm=.56,upper_mm=32.)
        np.testing.assert_allclose(movement(rows),-2.5)
        for key,value in (("growth_mm",float("nan")),("frames",46),("cross",[22]),("walk_cm",[-9.]*45)):
            b=deepcopy(rows)
            b["l"]["clips"]["Walk"][key]=value
            with self.assertRaises(ValueError):
                movement(b)
        rows["l"]["upper_mm"]=-25.
        with self.assertRaises(ValueError):
            movement(rows)

    def test_connectivity(self):
        for i in range(3):
            data={s:dict(extras=35 if i==0 else 0,clips={k:dict(frames=n,floating=[],open=[]) for k,n in CLIPS.items()}) for s in "lr"}
            attachments(data,i)
            for key in ("floating","open"):
                copy=deepcopy(data)
                copy["r"]["clips"]["Prone"][key]=[4]
                with self.assertRaises(ValueError):
                    attachments(copy,i)

    def test_views(self):
        self.assertEqual(CURRENT[:3],("Individual kit","Boots and knees","Pack shapes"))
        self.assertCountEqual(FEET,FITTING.values())
        self.assertEqual(len(FEET),8)
        self.assertEqual({k:v for k,v in VIEWS.items() if k not in FEET},prior.VIEWS)
        self.assertTrue(all(len(VIEWS[k].split())==6 for k in FEET))
        self.assertLessEqual(len(VIEWS),40)
