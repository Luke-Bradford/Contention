"""The proof needs an unambiguous model, foreground markings and the same battle twice."""
import unittest
from copy import deepcopy
import numpy as np
from twill_trace import poses,select_mask,pick
from twill_check import inspect,TAKES,markings,tone,BANDS,PLAIN,cameras,verify_timing
from twill_dye import linear
from twill_gallery import place,TITLE,OPEN,GROUP,OLDER,VIEWS


class Twill(unittest.TestCase):
    def test_camera_plan(self):
        self.assertEqual(poses("Cloud"),poses("Repeat"))
        self.assertEqual(poses("Cloud"),poses("Uniform"))
        self.assertEqual(list(poses("Close")),list(poses("Sun")))
        self.assertEqual(poses("Close"),poses("CloseSun"))
        self.assertEqual([k for k in poses("Sun") if poses("Sun")[k]!=poses("Close")[k]],["edpPass"])

    def test_height_and_overlay_use_same_frame(self):
        stamps="".join(f"-ContentionAt 15.3 s: Shot (capture after {i} frames)\n" for i in [369,459,549,639])
        verify_timing(stamps)
        with self.assertRaises(ValueError):verify_timing(stamps.replace("459","460"))
        for sky in ("Cloud","Sun"):
            for h in ("edp40","edp90"):
                self.assertEqual(cameras("Plain"+sky)[h+"Plain"],poses(sky)[h+"Tint"])

    def test_role_probe(self):
        a=np.zeros((560,1450,3),np.uint8)
        with self.assertRaises(ValueError):pick(a,"Cloud")
        a[420:470,1280:1380]=[216,19,18]
        self.assertEqual(pick(a,"Cloud"),(1,[5000,0,0]))
        a[470:500,1280:1380]=[25,240,25]
        with self.assertRaises(ValueError):pick(a,"Cloud")
        a[:]=[250,240,240]
        self.assertFalse(select_mask(a,0).any())

    def test_red(self):
        a=np.zeros((720,1500,3),np.uint8)
        # A red boundary and another actor must not count as either of the two front bands.
        a[:100,:]=[231,34,10]
        with self.assertRaises(ValueError):markings(a,a,"Cloud")
        for sl in BANDS["Cloud"]:a[sl]=[220,43,12]
        b=a.copy()
        b[BANDS["Cloud"][1]]=0
        self.assertEqual([v["retained"] for v in markings(a,b,"Cloud")],[1.,0.])

    def test_respect_display_units(self):
        a=np.full((62,60,3),91,np.uint8)
        self.assertEqual(tone(a,a[:,:,0]>40)["luma"],[91.,91.,91.])
        self.assertEqual(linear(255),1.)
        self.assertAlmostEqual(linear(127),.21223,4)

    def test_check_cohorts(self):
        report=dict(on={k:dict(over22=1240) for k in poses("Cloud")},
                    repeat={k:dict(over22=32) for k in poses("Cloud")},
                    overlap={s:{"edp40":92,"edp90":97} for s in ("Cloud","Sun")},
                    patch={s:dict(source=dict(luma=[189,213,234]),canvas=dict(luma=[53,86,102]),
                                  revised=dict(luma=[57,85,111]),redRetained=.97) for s in TAKES},
                    treatment={s:{k:dict(over22=7000 if k=="edpPass" else 110) for k in cameras(s)} for s in (*TAKES,*PLAIN)})
        inspect(report)
        for f in (lambda d:d["patch"]["CloseSun"].update(redRetained=.12),
                  lambda d:d["patch"]["Cloud"].update(revised=dict(luma=[170,209,230])),
                  lambda d:d["treatment"]["Cloud"]["adc40"].update(over22=500),
                  lambda d:d["treatment"]["PlainSun"]["edp40Plain"].update(over22=0),
                  lambda d:d["overlap"]["Cloud"].update(edp90=18),
                  lambda d:d["repeat"]["edp40"].update(over22=270)):
            bad=deepcopy(report)
            f(bad)
            with self.assertRaises(ValueError):inspect(bad)

    def test_gallery_replaces_older_subsets(self):
        groups={m:{s:{k:(m+"/"+s+"/"+k,None) for k in cameras(s)} for s in (*TAKES,*PLAIN,"Uniform")}
                for m in ("Reference","Dyed")}
        rows=[dict(name=v) for v in [OPEN,"Individual kit",*OLDER,GROUP,"Three transports"]]
        place(rows,str,groups)
        first=deepcopy(rows)
        place(rows,str,groups)
        self.assertEqual(rows,first)
        self.assertEqual([r["name"] for r in rows],[OPEN,TITLE,GROUP,"Individual kit","Three transports"])
        self.assertEqual(rows[1]["views"]["Canvas"],"Dyed/Close/edpPass")
        self.assertEqual(rows[1]["installed"]["Group in sun"],"Reference/Sun/edpPass")
        self.assertEqual(rows[2]["installed"]["EDP group"],"Dyed/Uniform/edpPass")
        self.assertEqual(rows[1]["installed"]["40 m"],"Reference/PlainCloud/edp40Plain")
        self.assertEqual(rows[1]["views"]["90 m in sun"],"Dyed/PlainSun/edp90Plain")
        self.assertEqual(rows[1]["views"]["Tint 90 m in sun"],"Dyed/Sun/edp90Tint")
        self.assertEqual(len(VIEWS),12)
        self.assertEqual(len(rows[1]["enlarge"]),10)
        self.assertEqual(rows[1]["focus"]["Tint 40 m"],rows[1]["focus"]["40 m in sun"])
        self.assertEqual(rows[1]["enlarge"]["90 m"],10)
        self.assertNotIn("Canvas",rows[1]["focus"])
