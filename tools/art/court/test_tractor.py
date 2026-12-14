"""Guard independent art selections, matched cameras and the parked-vehicle handoff."""
from dataclasses import asdict,replace
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from math import atan2,degrees
from tractor_kit import EXAMPLES,FARM,finish,seed,ENAMEL,PAINTS
from tractor_check import NAME,SLOTS,POSES,VIEWS,validate,levels,site
from tractor_bundle import members


class Tractor(TestCase):
    def test_same_id_after_shuffle_and_adding_more_vehicles(self):
        ids=[*EXAMPLES]+["yard/"+str(i) for i in range(200)]
        examples={k:finish(k) for k in EXAMPLES}
        all_looks={k:finish(k) for k in reversed(ids)}
        self.assertEqual(examples,{k:all_looks[k] for k in EXAMPLES})
        self.assertEqual(set(PAINTS),{f.paint for f in all_looks.values()})
        self.assertEqual([a.paint for a in examples.values()],["Carmine","Lake","Pine"])
        self.assertEqual(len({a.roof for a in examples.values()}),3)
        self.assertEqual([(a.beacon,a.box,a.weights,a.hatch) for a in examples.values()],
                         [(True,False,True,False),(False,True,True,True),(False,False,False,False)])

    def test_independent_choice_of_fittings(self):
        expected=finish(FARM)
        with patch("tractor_kit.seed",side_effect=lambda k,c:seed(k,c) ^ (1 if c=="tractor/lamp" else 0)):
            self.assertEqual(finish(FARM),replace(expected,beacon=False))
        for label in ENAMEL:
            self.assertTrue(all(0<x<1 for x in expected.pigment(label)))
        other=replace(expected,repair=False)
        self.assertEqual(other.pigment("Enamel"),expected.pigment("Enamel"))
        self.assertNotEqual(other.pigment("Tint"),expected.pigment("Tint"))

    def test_yard_identity(self):
        yard={"features":[dict(id="farm_tractor",asset="tractor",type="vehicle",
                polygon=[[216,386],[220,386],[220,390],[216,390]])],
              "terrain":[{"id":"farmyard","class":"urban","polygon":[[166,350],[246,350],[246,420],[166,420]]}]}
        self.assertEqual(site(yard,dict(seed=244))["hash"],4236718435)
        yard["features"][0]["polygon"][0][0]+=1
        with self.assertRaises(ValueError):
            site(yard,dict(seed=244))

    def test_front_rear_and_roof_look_at_vehicle(self):
        self.assertEqual(len(POSES),22)
        self.assertEqual(VIEWS["returning"],VIEWS["bonnet"])
        for key in ("east","side","rear","rearSun","bonnet","bonnetSun","roof"):
            x,y,_,_,angle,fov=VIEWS[key]
            look=degrees(atan2(y-388,218-x))
            self.assertLess(abs((angle-look+180)%360-180),fov/6,key)
        for name in POSES:
            if name.endswith("Sun"):
                self.assertEqual(VIEWS[name],VIEWS[name[:-3]])

    def test_missing_vehicle_or_disturbed_control(self):
        for label in POSES:
            with self.assertRaises(ValueError):
                validate(label,dict(full=3000,site=0))
        validate("shop",dict(full=50))
        validate("game150",dict(site=75))

    def test_lod_attachment_material_and_contact_invariants(self):
        material=["M_"+NAME+"_"+slot+("_1234" if slot=="Enamel" else "") for slot in SLOTS]
        info=dict(asset="/Game/Environment/Dressing/Meshes/"+NAME+"."+NAME,nanite=False,
                  triangles=32000,slots=list(SLOTS),materials=["/Game/Bench/Field/Tractor/"+m+"."+m for m in material])
        numbers=(32000,8000,2000)
        data=dict(mesh=info,hulls=0,chart="1234",lods=[dict(tris=n,uv=2,mapping=[0,1,2]) for n in numbers])
        files=[dict(lod=i,name=NAME+(f"_Detail{i}" if i else ""),units="metres",front="+X",pivot_m=[0,0,0],
                    finish=asdict(finish(FARM)),slots=list(SLOTS),mask=NAME+".png",triangles=n,contacts_mm=[-11]*4,
                    bounds=[[-2,-1,.03],[2,1,2.85]],size=[4,2,2.82]) for i,n in enumerate(numbers)]
        levels(data,files)
        for bad in (dict(pivot_m=[.1,0,0]),dict(contacts_mm=[-10,-10,12,12]),dict(triangles=49000),
                    dict(finish=asdict(finish(EXAMPLES[1]))),dict(slots=list(reversed(SLOTS)))):
            new=deepcopy(files)
            new[-1].update(bad)
            with self.assertRaises(ValueError):
                levels(data,new)
        info["materials"].pop()
        with self.assertRaises(ValueError):
            levels(data,files)

    def test_reject_stale_or_extra_packages(self):
        with patch("tractor_bundle.digest",return_value="a"*64),patch("tractor_bundle.mask_key",return_value="1234"):
            with self.assertRaisesRegex(ValueError,"Reopen current"):
                list(members({},{"packages":"stale"}))
            with self.assertRaisesRegex(ValueError,"Check registry"):
                list(members({},{"packages":"a"*64,"files":{"Content/Maps/Battle.umap":"x"}}))
