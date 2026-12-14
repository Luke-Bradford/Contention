"""Static wear placement, masks and matched farmyard camera checks."""
from unittest import TestCase
from unittest.mock import patch
from math import dist
import numpy as np
from apron_check import validate,VIEWS,cards,POSES,check_centres
from apron_survey import DOORS
from apron_kit import has_rim
from apron_press import press,STEP
from apron_routes import curve,paths


def lanes():
    return {p.name:p for p in paths(dict(tractor=dict(centre=[218,388]),trailer=dict(x=227,y=387)))}


class Farmyard(TestCase):
    def test_axles_and_thresholds(self):
        lanes_by_name=lanes()
        self.assertEqual(len(lanes_by_name),16)
        for name,x,y,gauge in (("rear",218,389,.834),("front",218,386.898,.736),("trailer",228.345,387,.868)):
            p=lanes_by_name[name]
            np.testing.assert_allclose((*p.line[-1],p.gauge),(x,y,gauge))
        for key,names in (("farm_barn",("east","barn","west")),("farm_shed",("store","storefront")),
                          ("farmhouse",("step",None,None,"house"))):
            for i,k in enumerate(names):
                if k:
                    self.assertEqual(list(lanes_by_name[k].line[-1]),DOORS[key][i])

    def test_no_discontinuous_corners(self):
        for p in lanes().values():
            pts=curve(p.line)
            self.assertTrue(all(q in pts for q in p.line))
            self.assertTrue(all(0<dist(a,b)<1.16 for a,b in zip(pts,pts[1:])))
        with self.assertRaises(ValueError):
            curve(((1,1),(1,1)))

    def test_no_seams_at_a_bake_boundary(self):
        x=216.61+np.arange(193,dtype=np.float32)[None,:]*STEP
        y=392.2-np.arange(80,dtype=np.float32)[:,None]*STEP
        routes=[(p,curve(p.line)) for p in lanes().values()]
        mix,n=press(x,y,routes)
        for start in (0,64):
            mm,nn=press(x[:,start:start+129],y,routes)
            for tile,full in ((mm,mix),(nn,n)):
                np.testing.assert_allclose(tile[:,1:-1],full[:,start+1:start+128],atol=.00001)
        self.assertTrue((mix>=0).all() and (mix<=1).all())
        self.assertGreater(np.ptp(mix[:,:,2]),.23)
        self.assertGreater(np.ptp(mix[:,:,1]),.31)
        np.testing.assert_allclose(np.linalg.norm(n*2-1,axis=2),1.,atol=.00001)

    def test_planted_plot_keeps_its_soil(self):
        grid=np.arange(8,dtype=np.float32)*STEP
        def coverage(a,b):
            return press(a+grid[None,:],b-grid[:,None],[])[0][:,:,3]
        self.assertTrue((coverage(180,415)==0.).all())
        self.assertTrue((coverage(220,385)==1.).all())
        self.assertTrue((coverage(167,369)==0.).all())

    def test_two_fixed_copies(self):
        visible=[(220.15,379.9),(231.03,394.95)]
        for (x,y),fitted in zip(visible,(True,False)):
            for correction in (-.3,0,.3):
                self.assertEqual(has_rim(x+correction,y),fitted)
        self.assertEqual([has_rim(*p) for p in reversed(visible)],[False,True])

    def test_repeated_centres_fail(self):
        bare=np.zeros((540,1100,3),dtype=np.uint8)
        fitted=bare.copy()
        fitted[430:500,822:1034]=[90,54,46]
        check_centres(fitted,bare)
        for a,b in ((bare,bare),(fitted,fitted),(bare,fitted)):
            with self.assertRaises(ValueError):
                check_centres(a,b)

    def test_gallery_omits_audit_cameras(self):
        pairs={k:(k,k+"-control") for k in POSES}
        with patch("apron_check.check",return_value=pairs):
            rows=cards(None,lambda p:p)
        labels=[k for r in rows for k in r["views"].values()]
        self.assertCountEqual(labels,[k for k in POSES if k not in ("shop","returning")])
        self.assertEqual(VIEWS["barn"],VIEWS["returning"])
        self.assertEqual(list(rows[-1]["views"].items())[0],("Together","loading"))
        for k in POSES:
            if k.endswith("Sun"):
                self.assertEqual(VIEWS[k],VIEWS[k[:-3]])
        for row in rows:
            self.assertEqual(row["installed"],{k:v+"-control" for k,v in row["views"].items()})

    def test_reject_vanished_or_leaking_surface(self):
        with self.assertRaises(ValueError):
            validate("shop",dict(full=2800))
        for k in ("game150","wheels","courtSun","sill"):
            with self.assertRaises(ValueError):
                validate(k,dict(site=0,full=1830000))
