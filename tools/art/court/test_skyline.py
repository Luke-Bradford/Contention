"""Geometry and timing contracts independent of private captures."""
from dataclasses import replace
import unittest
from test_proof import Geometry
from skyline import LOTS,build
from sky_check import graph
from sky_paths import PATHS
from sky_perf import sample


class Model(Geometry):
    def __init__(self,p):
        super().__init__()
        self.sites={}
        build(self,p)

    def register(self,key,w,rect,use):
        assert key not in self.sites
        self.sites[key]=(w.side,rect,use)

    def quad(self,mat,points):
        assert len(set(points))==4
        self.record("quad",mat,points)

    def face(self,mat,a,b,y,z,h):
        assert a<b and z<h
        self.record("face",mat,[(a,y,z),(b,y,h)])

    def reveal(self,mat,a,b,y,t,z,h):
        assert a<b and z<h and t>y
        self.record("reveal",mat,[(a,y,z),(b,t,h)])


class TestSkyline(unittest.TestCase):
    def test_plot_and_household(self):
        base=next(p for p in LOTS if p.name=="Cooperative")
        a=Model(base)
        other=replace(base,name="Another")
        b=Model(other)
        self.assertNotEqual(base.tint,other.tint)
        self.assertEqual(a.sites,b.sites)
        self.assertNotEqual(a.parts,b.parts)
        self.assertEqual(a.parts,Model(base).parts)
        # Choice of one household can't consume the random stream of another.
        keys=list(a.sites)
        def picks(order):
            return {k:base.roll(k+"/plant").random() for k in order}
        self.assertEqual(picks(keys),picks(reversed(keys)))

    def test_placements(self):
        shared=[p for p in LOTS if p.original=="Estate"]
        self.assertEqual(len(shared),3)
        self.assertEqual(len({p.wings for p in shared}),3)
        self.assertEqual({(p.width,p.depth) for p in shared},{(22,14)})
        self.assertEqual(len({p.xy for p in LOTS}),5)
        count=doors=0
        for p in LOTS:
            self.assertAlmostEqual(sum(w.length for w in p.wings),p.width)
            model=Model(p)
            self.assertEqual(len(model.sites),sum(k[3]=="reveal" for k in model.parts))
            count+=len(model.sites)
            doors+=sum(rect[2]<1 and use=="H" for side,rect,use in model.sites.values())
        self.assertEqual((count,doors),(725,14))

    def test_isolated_path(self):
        self.assertEqual(len(graph(PATHS)),31)
        with self.assertRaisesRegex(ValueError,"Disconnected"):
            graph([*PATHS,[(80,63),(80,71)]])

    def test_frame_counter_wrap(self):
        rows=[(f"2026.12.13-09.02.0{i*2}:250",str(n),"") for i,n in enumerate((820,940,60,180))]
        self.assertEqual(sample(rows),60)
        with self.assertRaises(ValueError):
            sample(rows[:-1])
