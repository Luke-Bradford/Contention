"""Regression checks for persistent appearance, wear and travel kit."""
import itertools
import json
import unittest
from collections import Counter
import numpy as np
from march_cast import ROSTER,TEAMS,KITS,cast,assign,appearance
from march_geometry import SWATCH,build
from march_check import POSES,GROUP,DETAIL,VIEWS,read,HERE


class MarchTest(unittest.TestCase):
    def test_identity(self):
        for team,people in ROSTER.items():
            original=cast()[team]
            for order in itertools.permutations(people):
                self.assertEqual(assign(team,order),original)
            self.assertCountEqual([row["kit"] for row in original.values()],KITS[team])
            for field in ("cut","weather"):
                self.assertEqual(len({tuple(v[field]) for v in original.values()}),3)

    def test_replacement_and_return(self):
        for team,keys in ROSTER.items():
            original=assign(team,keys)
            saved=json.loads(json.dumps(original))
            swapped=assign(team,[*keys[:2],"18"],saved)
            self.assertEqual(saved,original)
            self.assertTrue(original.items()<=swapped.items())
            self.assertEqual(assign(team,[*keys,"18"],swapped),swapped)

    def test_no_cross_faction_or_corrupt_records(self):
        for invalid in (["7","7"],[""],["a/b"],["a "],[1],["\0"]):
            with self.assertRaises(ValueError):
                assign("edp",invalid)
        with self.assertRaises(ValueError):
            assign("edp",["2"],cast()["adc"])
        with self.assertRaises(ValueError):
            appearance("adc","12","wrap")
        altered=cast()["adc"]
        altered["27"]["weather"][0]=0.
        with self.assertRaises(ValueError):
            assign("adc",["14"],altered)

    def test_load_does_not_reroll_cloth(self):
        for team in TEAMS:
            group=assign(team,[str(i) for i in range(80)])
            counts=Counter(r["kit"] for r in group.values())
            self.assertLessEqual(max(counts.values())-min(counts.values()),2)
            for key,person in group.items():
                plain=appearance(team,key,"plain")
                self.assertEqual(person["cut"],plain["cut"])
                self.assertEqual(person["weather"],plain["weather"])

    def test_staging(self):
        stage=read(HERE/"march_stage.json")
        self.assertEqual(len({r["phase"] for rows in stage.values() for r in rows}),6)
        self.assertEqual(set(POSES),set(GROUP.values())|set(DETAIL.values())|{"returnView"})
        self.assertEqual(VIEWS["returnView"],VIEWS["both"])
        self.assertEqual(VIEWS["groupSun"],VIEWS["both"])

    def test_closed_geometry_and_uv(self):
        for team in TEAMS:
            for kit in KITS[team][1:]:
                size=4500
                for lod in range(3):
                    m=build(kit,lod)
                    self.assertTrue(set(m.swatches)<=set(SWATCH))
                    self.assertEqual(len(m.swatches),len(m.faces))
                    self.assertLess(len(m.faces),size)
                    size=len(m.faces)
                    half=np.array([uv for _,uv,_ in m.faces],dtype=np.float16).astype(np.float32)
                    self.assertGreater(np.abs(np.linalg.det(half[:,1:]-half[:,0:1])).min(),1.e-9)
                    edges=Counter((i,j) for tri,_,_ in m.faces for i,j in zip(tri,tri[1:]+tri[:1]))
                    self.assertTrue(all(n==1 and edges[j,i]==1 for (i,j),n in edges.items()))
                    self.assertTrue(np.isfinite(m.points).all())


if __name__=="__main__":
    unittest.main()
