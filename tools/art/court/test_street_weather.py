"""Appearance choices stay put when the camera, roster or amount of damage changes."""
from dataclasses import replace
import unittest

import numpy as np

from bank_plots import row,resolve
from street_weather import draw,reduced,reproject,maintenance,CUT,DROP
from street_fittings import settings
from street_show import bindings,place,ENTRIES,CARD,mount


def facade():
    return dict(index=3,height=9,span=8,normal=[-1,0],top=[[0,6],[4,8.81],[8,6]],pipes=[.38],
                windows=[dict(kind=kind,x=x,sill=z,head=h,width=1)
                         for kind,x,z,h in (("door",5,.17,2.22),("window",2,.98,2.13),
                                            ("window",2,3.82,4.97),("attic",4,6.25,7.35))])


class StreetTest(unittest.TestCase):
    def test_only_the_loft_drops(self):
        original=facade()
        result=reduced(original)
        self.assertEqual(original,facade())
        self.assertEqual(result["windows"][:2],original["windows"][:2])
        self.assertEqual([w["kind"] for w in result["windows"]],["door","window","attic"])
        self.assertAlmostEqual(result["windows"][-1]["sill"],6.25-DROP)
        self.assertAlmostEqual(result["top"][1][1],8.81-DROP)
        with self.assertRaises(ValueError):reduced(dict(original,index=4))
        original["windows"][2]["sill"]=CUT-.04
        with self.assertRaises(ValueError):reduced(original)

    def test_cottage_texture_at_seam(self):
        stripe=np.broadcast_to(np.arange(508)[:,None,None]*.5,(508,7,3))
        original=np.rint(stripe).astype(np.uint8)
        mapped=reproject(original,facade())
        np.testing.assert_array_equal(original[330:],mapped[330:])
        self.assertAlmostEqual(mapped[86,0,0],(86+492*DROP/9)*.5,delta=1.)
        self.assertEqual(np.ptp(mapped[210:310]),0)

    def test_rain_and_undercoat_are_address_specific(self):
        a,b=("study/bank/"+n for n in ("31","35"))
        # Hold geometry fixed so the roof height cannot account for a change.
        first=draw(facade(),a,False)
        other=draw(facade(),b,False)
        repeat=draw(facade(),a,False)
        for x,y,z in zip(first,other,repeat,strict=True):
            np.testing.assert_array_equal(x,z)
            self.assertGreater(np.mean(abs(x.astype(float)-y)>8),.04)
        self.assertGreater(np.count_nonzero((first[1][:,:,2]>128)^(other[1][:,:,2]>128)),100)
        self.assertNotEqual(maintenance(a),maintenance(b))

    def test_appearance_does_not_depend_on_order_or_repaint(self):
        saved={p.no:settings(p) for p in row()}
        self.assertEqual(len({tuple(r["offset"]) for r in saved.values()}),9)
        for no in [35,39,31,35,37,33,38,32,34,36]:
            p=resolve(no)
            self.assertEqual(settings(replace(p,house=replace(p.house,paint=(1.,1.,1.)))),saved[no])
        exposed={str(p.no) for p in row() if p.house.canopy=="Tin"}
        self.assertEqual(exposed,set(ENTRIES))
        fits=[saved[int(n)]["box"] for n in ENTRIES]
        self.assertEqual({b["colour"] if b else None for b in fits},{None,"Red","Green","Blue"})
        self.assertIsNone(saved[37]["box"])
        for n,d in bindings().items():
            self.assertEqual(saved[int(n)],d["fit"])

    def test_clears_doors_and_windows(self):
        for i in range(1024):
            lot=resolve(i)
            info=settings(lot)
            self.assertTrue(all(0<=v<1 for v in info["offset"]))
            if not info["box"]:continue
            self.assertEqual(lot.house.canopy,"Tin")
            y=1.124+info["box"]["y"]
            self.assertGreater(y-.195,.687+.126/2)
            self.assertLess(y+.195,5-1.31735-1.22/2)
            self.assertLess(1.638+info["box"]["z"],1.879-.113/2)
            self.assertGreater(1.2075+info["box"]["z"],1.)

    def test_local_camera_rejects_wrong_door(self):
        from street_lots import lots,THRESHOLD
        door=next(p for p in lots() if p.number==35)
        pose=dict(eye=[1.251805,5.015918,1.395],target=[*door.place(0,THRESHOLD+1.91),1.108],lens=33.)
        mount("35",pose)
        with self.assertRaises(AssertionError):mount("31",pose)

    def test_comparison_is_easy_to_find_after_a_refresh(self):
        rows=[dict(name=n) for n in ("One house, three plots","Gardens","Nine houses","House finishes")]
        for _ in range(2):place(rows,dict(name=CARD))
        self.assertEqual([i["name"] for i in rows],
            ["Gardens","Nine houses",CARD,"One house, three plots","House finishes"])
