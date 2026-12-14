"""Check the axes independently, including rapid changes and disputed measurements."""
from copy import deepcopy
from unittest.mock import patch
import squad_gallery as page
import unittest
import numpy as np
from squad_light import HERE,CASES,lighting,cameras,combinations,read
from squad_read import tracks,location,SAMPLES
from step_contact import compare,support
import step_project as stage


class MotionLight(unittest.TestCase):
    def test_two_lights_and_two_overlay_states(self):
        day=read(HERE/"daylight.json")
        for case,(sky,tint) in CASES.items():
            prefix="-ContentionAt 1.0 s: Contention."
            s=sky.lower()
            lines=["LightRig overcast","SoldierTint "+str(int(tint)),"LightRig "+day[s]+" "+day["Village"][s]]
            log="\n".join(prefix+row for row in lines)
            lighting(log,case)
            with self.assertRaises(ValueError):lighting(log+"\n"+prefix+lines[1],case)
            for other in CASES:
                if other!=case:
                    with self.assertRaises(ValueError):lighting(log,other)

    def test_24_distinct_takes(self):
        r={case:{k:dict(video=case+k,source=dict(tag=case+k)) for k in cameras()} for case in CASES}
        self.assertEqual(sum(len(group) for group in r.values()),24)
        combinations(r)
        bad=deepcopy(r)
        bad["SunTint"]["heel"]["video"]=r["Cloud"]["heel"]["video"]
        with self.assertRaises(ValueError):combinations(bad)
        r["Sun"].pop("edp90")
        with self.assertRaises(ValueError):combinations(r)

    def test_marker_is_a_change_not_an_existing_colour(self):
        a=np.full((136,136,3),55,dtype=np.uint8)
        a[45:70,35:53,0]=245
        for k,channel in (("adc40",2),("edp40",0)):
            b=a.copy()
            b[58:82,74:85,channel]+=26
            v=location(k,(66,67),a,b)
            self.assertEqual(v["pixels"],264)
            self.assertEqual(v["shift"],26)
            self.assertEqual((v["x"],v["y"]),(79,70))
            with self.assertRaises(ValueError):location(k,(66,67),b,a)
            with self.assertRaises(ValueError):location(k,(66,67),a,a)

    def test_follow_uses_the_same_subject_in_both_skies(self):
        frames=[dict(frame=i,x=500+i,y=410) for i in SAMPLES]
        sky={"Sun":frames,"Cloud":deepcopy(frames)}
        t=tracks("edp90",sky)
        self.assertEqual(t[0],[0,500,410])
        self.assertEqual(t[-1],[119,619,410])
        sky["Cloud"][4]["x"]+=11
        with self.assertRaises(ValueError):tracks("edp90",sky)
        sky["Cloud"].pop()
        with self.assertRaises(ValueError):tracks("adc40",sky)

    def test_support_uses_both_boots(self):
        s=support([3.,-4.,2.],[-2.,4.,1.])
        self.assertEqual(s,dict(low=-4.,high=1.,worst=1,below=2,frames=3))
        for a,b in (([],[]),([1],[1,2]),([3.],[np.nan])):
            with self.assertRaises(ValueError):support(a,b)

    def test_pose_delta_ignores_quaternion_sign(self):
        v=[0,0,0,0,0,0,1,1,1,1]
        old=dict(skeleton={"foot_l":v},clips={"Run":dict(duration=1.,frames=[[v]])})
        after=deepcopy(old)
        f=after["clips"]["Run"]["frames"][0][0]=v.copy()
        f[2]=-4
        f[6]=-1
        result=compare(old,after)["Run"]
        self.assertEqual((result["maxCm"],result["maxQuat"]),(4.,0.))

    def test_gallery_rebuild_includes_lighting_and_checked_outfits(self):
        rows=[dict(name="Moving infantry")]
        film=rows[0]
        takes={(case,k):({60:"still"+case+k},case+k,"sha")
               for case in CASES for k in page.PEOPLE.values()}
        with (patch.object(page,"clips",return_value=takes),
              patch.object(page,"inspect",return_value={k:[[60,1,2]] for k in page.c.FOCUS}),
              patch.object(page,"movie_file",side_effect=lambda folder,movie,sha:movie),
              patch("step_gallery.RECORD") as record,patch("step_gallery.apply") as fits):
            record.is_file.return_value=True
            page.apply(rows,str)
            fits.assert_called_once_with(rows,str)
            record.is_file.return_value=False
            page.apply(rows,str)
            fits.assert_called_once()
        self.assertEqual(len(film["tracks"]),4)
        self.assertEqual(len(film["lighting"]),3)
        for case in CASES:
            group=film if case=="Cloud" else film["lighting"][case]
            for label,k in page.PEOPLE.items():
                self.assertEqual(group["clips"][label],case+k)
                self.assertEqual(group["views"][label],"still"+case+k)

    def test_inventory(self):
        old=stage.packages(stage.TAGS,stage.ROUTINE)
        new=stage.packages(stage.TAGS,stage.EXTRA)
        self.assertFalse(old&new)
        self.assertEqual((len(old),len(new)),(136,32))
        self.assertIn("Content/Units/Soldiers/Anims_edp_0/A_TurnLeft.uasset",new)
