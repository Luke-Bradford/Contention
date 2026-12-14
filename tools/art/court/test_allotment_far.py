"""The distance pass must keep the authored layout and plant identity."""
from copy import deepcopy
import unittest
from test_allotment import plots
from allotment_form import build
from allotment_far import reduced
from allotment_far_check import SHOTS,validate_model


class Distance(unittest.TestCase):
    def test_preserves_ground_and_seeded_details(self):
        for rec in plots():
            a,b=build(rec),reduced(rec)
            n=a.tags["ridges"]+a.tags["apron"]
            vertices={i for f in a.faces[:n] for i in f[0]}
            self.assertEqual(a.slots,b.slots)
            self.assertEqual(a.sites,b.sites)
            self.assertEqual(a.faces[:n],b.faces[:n])
            self.assertTrue(all(a.points[i]==b.points[i] and a.paint[i]==b.paint[i] for i in vertices))
            self.assertLess(sum(b.tags.values()),sum(a.tags.values())*.41)
            self.assertEqual({i for f in b.faces for i in f[0]},set(range(len(b.points))))
            self.assertEqual(len(b.charts)*8,b.tags["leaves"]*9)
            original={(a.points[v],uv,a.paint[v]) for v,uv in a.charts.items()}
            self.assertTrue(all((b.points[v],uv,b.paint[v]) in original for v,uv in b.charts.items()))
            if a.sites:
                self.assertEqual(b.tags["stems"],20*len(b.sites))
                self.assertEqual(b.tags["leaves"],8*sum(uv[0]<.013 and uv[1]<.015 for uv in a.charts.values()))
            else:
                self.assertEqual(a.tags["old canes"],b.tags["stems"])

    def test_distance_rejects_regenerated_crop_and_reassigned_material(self):
        rec=dict(slots=["soil"],sites=[[1,2,3,False]],plot={},gate=[],address="E2",pivot_m=[],
                 parts=dict(ridges=1,apron=2),triangles=3)
        art=dict(pivot=[],address="E2",hulls=0,
                 mesh=dict(materials=["dark"],slots=["soil"],asset="a",nanite=False,triangles=3))
        ref=dict(rec,triangles=10)
        validate_model("sample",ref,rec,art,art)
        with self.assertRaises(ValueError):
            validate_model("sample",ref,dict(rec,sites=[[1,2,3,True]]),art,art)
        other=deepcopy(art)
        other["mesh"]["materials"]=["light"]
        with self.assertRaises(ValueError):
            validate_model("sample",ref,rec,art,other)

    def test_game_views_and_unchanged_shop_front(self):
        self.assertEqual(SHOTS,("game150","game90","game40","shop40","door","game40Sun","shop40Sun","game90Sun"))
