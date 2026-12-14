"""Reject false identifications, swapped sources and oversized differences in controls."""
import unittest
import numpy as np
from step_role import identify,close
from step_gallery import insert,CHOICES
from step_check import changed


class Steps(unittest.TestCase):
    def test_require_a_new_dominant_channel(self):
        rgb=np.full((20,20,3),60,np.uint8)
        rgb[:10,:,0]=200
        self.assertIsNone(identify(rgb,rgb,50)["role"])
        for channel in range(3):
            mark=rgb.copy()
            mark[10:,:,channel]=180
            result=identify(rgb,mark,50)
            self.assertEqual(result["role"],channel+1)
            self.assertEqual(sum(result["counts"]),200)
            self.assertIsNone(identify(rgb,mark,250)["role"])
        mark[10:15,:,2]=60
        mark[10:15,:,1]=180
        self.assertIsNone(identify(rgb,mark,25)["role"])
        with self.assertRaises(ValueError):identify(rgb,mark[:10],25)

    def test_require_consistent_foreground(self):
        samples={k:dict(role=2) for k in ("pack","jacket","legs")}
        self.assertEqual(close(samples),2)
        for mismatch in (1,3,None):
            samples["legs"]["role"]=mismatch
            with self.assertRaises(ValueError):close(samples)
        del samples["legs"]
        with self.assertRaises(ValueError):close(samples)

    def test_change_count_does_not_wrap(self):
        x=np.array([[[0,0,0],[240,0,0],[0,0,255],[1,2,3]]],np.uint8)
        y=np.array([[[0,0,23],[0,0,0],[0,0,254],[1,24,3]]],np.uint8)
        self.assertEqual(changed(x,y),2)
        self.assertEqual(changed(y,x),2)

    def test_adc_views_do_not_displace_edp(self):
        films={k:dict(heel={i:k+str(i) for i,_ in CHOICES.values()}) for k in ("Current","Fitted")}
        delta=dict(heel={str(i):dict(ankle=2,boot=3456) for i,_ in CHOICES.values()})
        road=dict(name="Road crossing",views={"Planted":"EDP"},installed={},focus={},enlarge={"Planted":5,"Landing":5})
        for n in range(2):insert([road],str,films,delta)
        self.assertEqual(road["views"]["Planted"],"EDP")
        self.assertEqual(len(road["enlarge"]),4)
        for label,(i,centre) in CHOICES.items():
            self.assertEqual(road["views"][label],"Fitted"+str(i))
            self.assertEqual(road["installed"][label],"Current"+str(i))
            self.assertEqual(road["focus"][label],centre)
        delta["heel"]["60"]["ankle"]=333
        with self.assertRaises(ValueError):insert([road],str,films,delta)
        delta["heel"]["60"].update(ankle=1,boot=0)
        with self.assertRaises(ValueError):insert([road],str,films,delta)
