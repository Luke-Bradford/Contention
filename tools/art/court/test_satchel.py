"""Coverage for the second role, fixed light, role diagnostics and the single review page."""
import unittest
from copy import deepcopy
from unittest.mock import patch
import numpy as np
import satchel_check as verify
from satchel_check import cameras,old,BANDS,CLOSE
from twill_gallery import place,TITLE,OPEN,GROUP


def sample():
    take={"source":{"pixels":20000,"luma":[100,221,236]},"revised":{"luma":[54,81,119]},"red":.98}
    height={"pixels":90,"Plain":[[-3.2,0],[-17.,0]],"Tint":[[-5,0],[-18.,0]]}
    return dict(on={k:dict(over22=570) for k in cameras("Cloud")},
                repeat={k:dict(over22=4) for k in cameras("Cloud")},
                first={s:dict(luma=[53,86,109],red=.97) for s in old.TAKES},
                cloth={s:{k:deepcopy(take) for k in CLOSE} for s in ("Follow","FollowSun")},
                unchanged={k:dict(over22=11) for k in cameras("Cloud") if k.startswith("adc")},
                contrast={s:{role:deepcopy(height) for role in ("low","high")} for s in ("Sun40","Sun90","Cloud40","Cloud90")})


class Satchel(unittest.TestCase):
    def test_separate_bags_and_bands(self):
        a=sample()
        verify.inspect(a)
        for f in (lambda d:d["first"].pop("Sun"),
                  lambda d:d["contrast"]["Cloud90"].pop("high"),
                  lambda d:d["contrast"]["Sun40"]["low"].update(Plain=[[-3.2,-2],[-4,-1]]),
                  lambda d:d["cloth"]["FollowSun"]["back"].update(red=.09),
                  lambda d:d["cloth"]["Follow"]["approach"]["revised"].update(luma=[21,207,231]),
                  lambda d:d["repeat"]["edpSide"].update(over22=330),
                  lambda d:d["unchanged"]["adc40"].update(over22=974)):
            bad=deepcopy(a)
            f(bad)
            with self.assertRaises(ValueError):verify.inspect(bad)

    def test_high_bag_mask_and_arm(self):
        probe=np.zeros((720,1500,3),np.uint8)
        old=np.full_like(probe,233)
        revised=np.full_like(probe,83)
        probe[275:420,711:905]=[245,3,2]
        with self.assertRaises(ValueError):verify.cloth(probe,old,revised,"back")
        probe[475:616,702:853]=[3,245,2]
        with self.assertRaises(ValueError):verify.cloth(probe,old,revised,"back")
        for region in BANDS.values():
            old[region]=[82,20,26]
            revised[region]=old[region]
        a=verify.cloth(probe,old,revised,"back")
        self.assertEqual(a["source"]["pixels"],141*151)
        self.assertEqual(a["revised"]["luma"],[83.,83.,83.])
        self.assertEqual(a["red"],1.)

    def test_compare_on_the_same_pixels(self):
        def frames():
            return {"PlainSun":{"edp40Plain":np.full((1080,1920,3),132,np.uint8)},
                    "Sun":{"edp40Tint":np.full((1080,1920,3),132,np.uint8)}}
        prior={m:frames() for m in ("Reference","Dyed")}
        current=frames()
        for s,k in [("PlainSun","edp40Plain"),("Sun","edp40Tint")]:
            rect=np.s_[922:948,1515:1525]
            prior["Reference"][s][k][rect]=210
            prior["Dyed"][s][k][rect]=124
            current[s][k][rect]=102
        with patch.object(verify,"photo",side_effect=lambda f:f):
            result=verify.contrast(prior,current,"Sun",40,False)
            self.assertEqual(result["pixels"],260)
            self.assertEqual(result["Plain"],[[-8.,0.],[-30.,0.]])
            with self.assertRaises(ValueError):verify.contrast(prior,current,"Sun",40,True)
            current["Sun"]["edp40Tint"][391:402,576:585]=82
            with self.assertRaises(ValueError):verify.contrast(prior,current,"Sun",40,True)

    def test_both_roles_in_one_card(self):
        data={m:{s:{k:(m+"/"+s+"/"+k,None) for k in (CLOSE if s.startswith("Follow") else cameras(s))}
                 for s in verify.SETS} for m in ("Reference","Dyed")}
        rows=[dict(name=k) for k in (OPEN,GROUP,"Vehicles")]
        for _ in range(2):place(rows,str,data)
        self.assertEqual([r["name"] for r in rows],[OPEN,TITLE,GROUP,"Vehicles"])
        card=rows[1]
        self.assertEqual(card["views"]["Rear"],"Dyed/Follow/back")
        self.assertEqual(card["installed"]["Seam in sun"],"Reference/FollowSun/seam")
        self.assertEqual(len(card["otherFocus"]),8)
        for k,p in card["otherFocus"].items():
            self.assertIn(k,card["enlarge"])
            self.assertLess(p[0],card["focus"][k][0])
            self.assertNotEqual(card["views"][k],card["installed"][k])
