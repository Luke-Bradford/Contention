"""Topology, layout and rendering contracts for the two pocket groups."""
from collections import Counter
import unittest
import numpy as np
from drape_check import TEAMS,VIEWS,FITTING,glove
from drape_cloth import pockets,TAGS


class PocketTest(unittest.TestCase):
    def test_panels(self):
        for t in TEAMS:
            for level in (0,1):
                p=pockets(t,level)
                self.assertEqual(set(p.bones),{"spine_03"})
                self.assertTrue(set(p.labels)<=TAGS.keys())
                self.assertEqual(set(p.labels)==TAGS.keys(),level==0)
                self.assertLessEqual(len(p.faces),410 if level else 2800)
                edges=Counter((i,j) for tri,_,_ in p.faces for i,j in zip(tri,tri[1:]+tri[:1]))
                self.assertTrue(all(n==1 and edges[b,a]==1 for (a,b),n in edges.items()))
                xyz=np.asarray(p.points)
                for tri,uv,_ in p.faces:
                    self.assertEqual(len(set(p.labels[v] for v in tri)),1)
                    a,b,c=xyz[list(tri)]
                    self.assertGreater(np.linalg.norm(np.cross(b-a,c-a)),.1)
                self.assertTrue(np.all(np.isfinite(xyz)))
                self.assertLess(float(abs(xyz[:,0]).max()),202.)
                self.assertGreater(float(xyz[:,1].min()),-310.)

    def test_tag_and_fan(self):
        for index,tag in enumerate(TAGS.values()):
            for fan in (0,1):
                for raw in [tag+.0025*fan,float(np.float16(tag+.0025*fan))]:
                    value=float(np.float16(1.-raw))
                    self.assertTrue(.407<value<.468)
                    if tag==TAGS["bib"]:
                        self.assertGreater(value,.462)
                        continue
                    self.assertLess(value,.462)
                    reading=(.46-value)*125.
                    self.assertEqual(round(reading),index)
                    self.assertEqual(reading-index>.15,bool(fan))

    def test_views(self):
        self.assertEqual(set(VIEWS),set(glove.VIEWS)|set(FITTING.values()))
        self.assertFalse(set(glove.VIEWS)&set(FITTING.values()))
        self.assertTrue(glove.VIEWS.items()<=VIEWS.items())
        self.assertEqual(len(VIEWS),31)
