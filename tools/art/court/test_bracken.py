"""Regression checks for repeated ground plants, image controls and frame timing."""
import unittest
from unittest.mock import patch
from copy import deepcopy
import numpy as np
from bracken_atlas import atlas
import bracken_check as checks
from bracken_perf import report,ORDER,KEYS
import crossing_gallery as page


class WinterPlants(unittest.TestCase):
    def test_fine_detail(self):
        a=atlas(192)
        np.testing.assert_array_equal(a,atlas(192))
        parts=[a[y:y+192,x:x+192,0] for x in (0,192) for y in (0,192)]
        for i,p in enumerate(parts):
            mask=p>60
            self.assertTrue(.08<mask.mean()<.4)
            self.assertTrue(mask[:,94:98].any(1).mean()>.9)
            self.assertFalse(mask[:,[0,-1]].any())
            for b in parts[:i]:self.assertGreater(np.count_nonzero(mask!=(b>60)),2000)

    def test_photometry(self):
        a=np.full((48,48,3),220,np.uint8)
        self.assertEqual(checks.sample(a)["pale"],1.)
        a[:24]=100
        self.assertEqual(checks.sample(a)["spread"],120.)
        self.assertEqual(checks.sample(a)["pale"],.5)
        with self.assertRaises(ValueError):checks.sample(a[:0])

    def test_glare_control(self):
        data={k:dict(over22=50000) for k in checks.VIEWS}
        data["control"]["over22"]=0
        data["path"]["trees"]=dict(over22=5000)
        for k in ("south","heel"):
            data[k].update(sky=[dict(median=211),dict(median=211)],
                           asphalt=[dict(median=115),dict(median=115)],
                           grass=[dict(pale=.85,spread=3),dict(pale=.01,spread=15)])
        checks.ensure({"Sun":data})
        for region,field,v in [("sky","median",162),("asphalt","median",199),
                               ("grass","pale",.68),("grass","spread",5)]:
            q=deepcopy(data)
            q["south"][region][1][field]=v
            with self.assertRaises(ValueError):checks.ensure({"Sun":q})
        data["path"]["trees"]["over22"]=2
        with self.assertRaises(ValueError):checks.ensure({"Sun":data})

    def test_close_camera(self):
        a=dict(output_size=[1920,1080],frozen=True,eye_sim_m=[531.9,876],eye_z_m=2.98,pitch_deg=-10,
               yaw_deg=8,roll_deg=0,fov_h_deg=48,height_above_ground_m=1.2,ev100=12.2,light_preset="lowsun",
               screen_percentage=100,scalability_level=2,dynamic_resolution_mode=0)
        checks.camera("fronds",a,"Sun",a)
        with self.assertRaises(ValueError):checks.camera("fronds",a,"Cloud",None)
        with self.assertRaises(ValueError):checks.camera("fronds",{**a,"height_above_ground_m":.1},"Sun",None)

    def test_balanced_runs(self):
        rows={key:dict(timing={k:t for k in KEYS}) for key,t in zip(ORDER,(13,14,15,17))}
        self.assertEqual(report(rows)["adc40"],dict(earlier=15,current=14.5,changes=[1,-2],baselineSpread=4))
        with self.assertRaises(ValueError):report(dict(reversed(rows.items())))

    def test_comparison_replaces_the_old_views(self):
        frames={(mode,sky):{k:(mode+sky+k,None) for k in checks.VIEWS}
                for mode in ("Tar","Base") for sky in ("Cloud","Sun","Tint")}
        woods={k:("Control/"+k,"Revised/"+k) for k in page.WOODLAND}
        files={k:("poster"+k,k,k) for k in page.PEOPLE.values()}
        contact={"Landing":("a","b"),"Planted":("c","d")}
        rows=[dict(name=n) for n in ("Squad uniforms","Moving infantry","Three transports")]
        # Exercise the original six-clip layout independently of private studies on disk.
        with (patch.object(page,"studies",return_value=(frames,files,contact,woods)),
              patch.object(page,"movie_file",return_value="clip"),patch("squad_read.REPORT") as report):
            report.is_file.return_value=False
            for _ in range(2):page.current(rows,str,None)
        self.assertEqual([r["name"] for r in rows],["Squad uniforms",*page.TITLES,"Three transports"])
        ground=rows[3]
        self.assertEqual(ground["views"]["Bracken"],"Revised/Bracken")
        self.assertEqual(ground["installed"]["Sunlit verge"],"BaseSunsouth")
        self.assertEqual(ground["views"]["Planted"],"d")
        self.assertEqual(list(ground["views"]),list(ground["installed"]))
        self.assertEqual(len(ground["views"]),17)
        self.assertEqual(len(rows[1]["clips"]),6)


class MapViews(unittest.TestCase):
    @staticmethod
    def camera(k):
        import bracken_map as m
        x,y,z,pitch,yaw,fov=map(float,m.POSES[k][2].split())
        return dict(frozen=True,output_size=[1920,1080],scalability_level=2,light_preset="lowsun",
                    dynamic_resolution_mode=0,screen_percentage=100,height_above_ground_m=z-.1,eye_sim_m=[x,y],
                    eye_z_m=z,pitch_deg=pitch,yaw_deg=yaw,roll_deg=0,fov_h_deg=fov,ev100=12.2)

    def test_aerial_extent(self):
        import bracken_map as m
        for name in m.POSES:
            info=self.camera(name)
            view=m.projection(name,info)
            if name=="horizon":
                self.assertIsNone(view)
                continue
            self.assertAlmostEqual(view["w"]/view["h"],16/9,places=4)
            self.assertEqual(view["y"],1024-info["eye_sim_m"][1])
            if name=="whole":self.assertGreaterEqual(view["h"],1024)
            with self.assertRaises(AssertionError):m.projection(name,{**info,"yaw_deg":0})

    def test_each_local_view(self):
        import bracken_map as m
        points=[(206,385,200,"farm"),(512,520,200,"village"),(690,720,450,"ridge"),
                (502,100,200,"south"),(520,892,200,"north"),(806,504,98,"eastBarn"),(546,774,98,"northBarn")]
        shots=sorted((m.projection(n,self.camera(n)) for n in m.POSES if n!="horizon"),key=lambda v:v["h"])
        for x,y,size,key in points:
            shot=next(v for v in shots if abs(x-v["x"])+size/2<=v["w"]/2 and abs(1024-y-v["y"])+size/2<=v["h"]/2)
            self.assertEqual(shot["id"],key)

    def test_authored_and_generated(self):
        import bracken_map as m
        from pathlib import Path
        data=dict(id="greybox_01",size_m=1024,terrain=[],trees=[],relief=[],
                  features=[dict(type="building",id=k) for k in ("cottage","shop","barn")])
        scenario=dict(map=data["id"],victory=dict(points=[]))
        log="".join(f"Map view: building {k} (sample, 1 floors, state 0): {detail}\n"
                    for k,detail in (("cottage","run-20 model"),("shop","run-20 model"),
                                     ("barn","18 windows, 4 entrances, 0 rubble, top 9.3 m")))
        def mock_file(p):return p.name=="SM_cottage.uasset" or (p.parent.name=="trial" and p.name=="SM_shop.uasset")
        with patch.object(Path,"is_file",mock_file):
            def run(s):return m.locations(data,scenario,s,Path("installed"),Path("trial"))
            record=run(log*2)
            self.assertEqual(record["trialBuildings"],2)
            self.assertEqual([f["trialOnly"] for f in record["footprints"]],[False,True,False])
            with self.assertRaises(ValueError):run(log)
            with self.assertRaises(ValueError):run((log*2).replace("18 windows, 4 entrances, 0 rubble, top 9.3 m","run-20 model"))


class AppearanceMatch(unittest.TestCase):
    def test_both_bands_without_the_background(self):
        a=np.zeros((600,1200,3),np.uint8)
        for y in (300,440):a[y:y+10,880:906,0]=140
        b=a.copy()
        b[350:390,848:943]=130
        page.match_pose(a,b)
        with self.assertRaises(ValueError):page.match_pose(a,np.roll(b,4,axis=1))
        b[300:310]=0
        with self.assertRaises(ValueError):page.match_pose(a,b)
