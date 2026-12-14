"""Controls for per-placement material selection and independent mask resolution."""
import unittest
import numpy as np
from wash_bake import level
from wash_check import compare,details
from wash_perf import residency
from wash_project import MASKS,HOUSES
from pigment_project import CHANNELS,floats,parameters
from pigment_check import POSES,inspect


class Wash(unittest.TestCase):
    def test_mask_is_linear_and_alpha_is_data(self):
        x=np.array([[[255,0,0,0],[255,0,0,0]],[[255,0,0,0],[0,255,30,255]]],np.uint8)
        np.testing.assert_array_equal(level(x,2),[[[191,64,8,64]]])
        np.testing.assert_array_equal(level(x[:,:,:3],2),[[[191,64,8]]])

    def test_blocks(self):
        a=np.full((8,12,4),255,np.uint8)
        a[4:,4:8,2]=0
        b=level(a,4)
        self.assertEqual(b.shape,(2,3,4))
        self.assertEqual(int(b.sum()),23*255)
        self.assertEqual(b[1,1,2],0)
        for x,f in ((a,1),(a,8),(a[:,:7],4),(a.astype(float),2),(a[:,:,0],4)):
            with self.assertRaises(ValueError):level(x,f)

    def test_measurements(self):
        a=np.zeros((2,2,3),np.uint8)
        b=a.copy()
        b[0]=[[23,23,23],[22,8,0]]
        self.assertEqual(compare(a,b)["over22"],1)
        self.assertEqual(compare(b,a)["over8"],2)
        self.assertEqual(compare(b,a,b[:,:,0]==22)["p95"],22)
        with self.assertRaises(ValueError):compare(a,b,a[:,:,0]>0)
        c=np.tile(np.arange(1000,dtype=np.int16)[None,:,None],(720,1,3))
        self.assertEqual(details("whole_street",c,c)["mark"]["edgeRatio"],1)

    def test_mixed(self):
        from pigment_project import sources
        m=sources("Mixed")
        self.assertEqual(sum(v=="Full" for v in m.values()),2)
        for k,v in m.items():
            self.assertEqual(v,"Full" if MASKS[k][1]=="Coat" else "Half")

    def test_resident(self):
        def log(k):
            return "Log: 2048x1024 (1366 KB, bias 0), 2048x1024 (1366 KB), PF_DXT1, TEXTUREGROUP_World, /Game/"+k[8:-7]+", NO, NO"
        report="\n".join(log(k) for k in MASKS)
        self.assertEqual(residency(report,2)["totalKiB"],8196)
        for text,scale in ((report,4),(report+"\n"+report,2),("\n".join(report.splitlines()[1:]),2)):
            with self.assertRaises(ValueError):residency(text,scale)

    def test_controls_and_cpp_channels(self):
        self.assertEqual(parameters("Live"),dict(PaintIndex=0,Lightness=1,Band=2,Dust=3,DampLevel=4,Chalk=5))
        a,b=HOUSES
        self.assertEqual(parameters("Swap")[a],parameters("Static")[b])
        self.assertEqual(parameters("Swap")[b],parameters("Static")[a])
        self.assertNotEqual(parameters("Static")[a],parameters("Static")[b])
        self.assertEqual(list(floats("greybox_01/"+a).values()),
            [0.1694079041481018,0.5576671957969666,0.02612903341650963,
             0.5560266971588135,0.884823739528656,0.17382149398326874])
        for key in ("", "bad\0id"):
            with self.assertRaises(ValueError):floats(key)

    def test_one_gallery(self):
        from placement_gallery import finishes,outfits,place,FIELD
        views={m:{k:(m+"/"+k,None) for k in POSES} for m in ("Live","Swap","Full","FullOther")}
        rows=[dict(name="Nine houses")]
        art=finishes(str,views)
        place(rows,art)
        place(rows,art)
        self.assertEqual(len(rows),4)
        self.assertTrue(rows[1]["views"]["By the car"].startswith("Live/"))
        self.assertTrue(rows[2]["installed"]["Structural"].startswith("Swap/"))
        self.assertTrue(rows[3]["installed"]["Red door"].startswith("FullOther/"))
        roster={m:{k:(m+"/"+k,None) for k in FIELD.values()} for m in ("Personal","Uniform")}
        units=[dict(name="Squad uniforms")]
        outfits(units,str,roster)
        self.assertEqual(len(units),1)
        self.assertEqual(units[0]["views"]["ADC close"],"Personal/adcNear")
        self.assertEqual(units[0]["installed"]["EDP tint 90 m"],"Uniform/edp90Tint")

    def test_population(self):
        row=[floats("district/"+str(i)) for i in range(4096)]
        for k in CHANNELS:
            self.assertGreater(len(set(r[k] for r in row)),4080)
        colour=np.bincount([min(5,int(r["PaintIndex"]*6)) for r in row])
        self.assertEqual(len(colour),6)
        self.assertTrue(all(570<n<800 for n in colour))

    def test_guard_against_inactive_inputs(self):
        result=dict(fixed={k:dict(over22=0,mean=.399,p95=2) for k in POSES},
                    changed={k:0 if k=="whole_shop" else 170000 for k in POSES},
                    mark={m+"_"+s:[1.,8.] for m in ("Live","Swap") for s in ("light","open","reset")})
        inspect(result)
        result["changed"]["ruin_corner"]=0
        with self.assertRaises(ValueError):inspect(result)
        result["changed"]["ruin_corner"]=9000
        result["fixed"]["open_corner"]["over22"]=201
        with self.assertRaises(ValueError):inspect(result)
