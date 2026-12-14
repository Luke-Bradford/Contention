"""Static street contracts, independent of Blender and the shared game code."""
import math
import unittest

import fog
import fog_detail
from test_proof import parts
from walkers import walker,column


class Rings:
    def __init__(self):
        self.items=[]

    def loft(self,rings,mat,smooth):
        assert all(len(ring)==len(rings[0])>=3 for ring in rings)
        assert smooth and mat in set(fog.TONE)|set(fog_detail.SURFACES)
        self.items.append((mat,rings))


class TestFog(unittest.TestCase):
    def test_metric_footprints(self):
        self.assertEqual(len(fog.PLAN),18)
        for key in ("west","east"):
            row=fog.PLAN[key]
            a,b=[n/2 for n in row["size"]]
            theta=math.radians(-row["yaw"])
            x,y=fog.origin(row)
            u=-a if key=="west" else a
            self.assertAlmostEqual(x+u*math.cos(theta)+b*math.sin(theta),row["front"][0])
            self.assertAlmostEqual(y+u*math.sin(theta)-b*math.cos(theta),row["front"][1])

    def test_models(self):
        surfaces=set(fog.TONE)|set(fog_detail.SURFACES)
        for key in fog.PARTS:
            if key=="column":
                continue
            def build(m):
                fog.model(m,key,False)
            result=parts(build)
            self.assertTrue(result)
            self.assertEqual(result,parts(build))
            self.assertFalse({p[4] for p in result}-surfaces)
            if key in ("east","west"):
                self.assertTrue({"Glass","Clear","Cloud","Rust","Plank"}<={p[4] for p in result})
                self.assertEqual(any(p[0]=="Stacks" for p in result),key=="east")
                self.assertEqual(any(p[4]=="Gable" for p in result),key=="west")

    def test_people_use_distinct_deterministic_gaits(self):
        places=fog.PLAN["column"]["people"]
        group=Rings()
        heights=column(group,places)
        self.assertEqual(len(set(heights)),8)
        self.assertTrue(all(1.53<h<1.99 for h in heights))
        strides=set()
        at=0
        profiles=set()
        for i,(x,y) in enumerate(places):
            body=Rings()
            walker(body,f"mill/{i}",x,y)
            n=len(body.items)
            self.assertEqual(body.items,group.items[at:at+n])
            at+=n
            profiles.add(n)
            feet=[rings[0] for mat,rings in body.items if mat=="Soot" and rings[0][0][2]<.17]
            self.assertEqual(len(feet),2)
            self.assertAlmostEqual(min(r[0][2] for r in feet),0)
            strides.add(round(feet[0][0][1]-feet[1][0][1],3))
        self.assertEqual(len(strides),8)
        self.assertGreater(len(profiles),1)
        self.assertEqual(at,len(group.items))
