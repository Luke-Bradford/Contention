"""Stable address finishes, actual state selection and local comparison controls."""
import unittest
from copy import deepcopy
import numpy as np
from patina_bake import panel,identity
from patina_check import switches,registration,inspect,POSES,STAGES,CFG
from patina_gallery import place,TITLES,cards
from wall_weather import panel as plaster

KEY="greybox_01/village_house_4"
WALL=dict(index=2,normal=(0,1),span=9.,height=9.,pipes=[5.4],top=[[0.,6.],[9.,6.]],
          windows=[dict(kind="window",x=3.,width=1.06,sill=1.2,head=2.32),
                   dict(kind="door",x=6.12,width=1.,sill=.4,head=2.7)])


class Finishes(unittest.TestCase):
    def test_identity(self):
        keys=[f"street/{i}" for i in range(1536)]
        stored={k:identity(k) for k in keys}
        reverse={k:identity(k) for k in ["other/33",*keys[::-1]]}
        del reverse["other/33"]
        self.assertEqual(stored,reverse)
        self.assertEqual(len(set(d["paint"] for d in stored.values())),4)
        self.assertEqual(len({(tuple(d["colours"]["Wash"]),d["wet"],d["age"]) for d in stored.values()}),len(stored))
        for invalid in ["",None,"aa\0bb"]:
            with self.assertRaises(ValueError):identity(invalid)

    def test_opening_order(self):
        plot=identity(KEY)
        a=panel(WALL,plot,1)
        b=panel({**WALL,"windows":WALL["windows"][::-1]},plot,1)
        np.testing.assert_array_equal(a,b)
        self.assertEqual(a.shape,(508,340,4))
        self.assertEqual(a.dtype,np.uint8)
        self.assertGreater(float(np.mean(a[-32:,:,0])),float(np.mean(a[201:234,:,0])))
        self.assertGreater(a[467,:,3].mean(),240)
        self.assertLess(a[208,:,3].mean(),5)

    def test_colour_and_repairs_are_independent(self):
        one=identity(KEY)
        two=identity(KEY+"/second")
        a=panel(WALL,one,1)
        b=panel(WALL,{**one,"colours":two["colours"]},1)
        np.testing.assert_array_equal(a,b)
        c=panel(WALL,two,1)
        self.assertGreater(np.abs(a.astype(float)-c).mean(),12)
        old,alt=[plaster(WALL,"Granary",q["key"],1) for q in (one,two)]
        for i in range(2):
            self.assertGreater(np.count_nonzero(old[i]!=alt[i]),9000)

    def test_registration(self):
        sample=np.random.default_rng(3).integers(0,227,size=(45,98,3),dtype=np.int16)
        exact,displaced=registration(sample+2,sample)
        self.assertEqual(exact,2)
        self.assertGreater(displaced,60)

    def test_state_log(self):
        msg="Map view: building village_house_4 (house_rendered, 2 floors, state "
        lines=[msg+"0): run-20 model","Map view: building village_house_5 (house_rendered, 2 floors, state 0): run-20 model"]
        for k,n in STAGES.items():
            lines.append(f"-ContentionAt 34.0 s: Contention.BuildingState 7 {n}")
            if k!="whole":
                lines.append(msg+str(max(n,0))+"): "+("authored model SM_village_house_4_s"+str(n) if n>0 else "run-20 model"))
            lines.extend("CameraWrite: abc/"+k+"_"+v+".json done" for v in CFG["steps"][k]["poses"])
        log="\n".join(lines)
        switches(log)
        for wrong in (log.replace("7 2","7 3"),log.replace("_s1","_s3"),log.replace("back_corner","wrong")):
            with self.assertRaises(ValueError):switches(wrong)

    def test_compare_gates(self):
        observation=dict(different={p:200000 for p in POSES},mark={
            m+"_"+k:[1.,8.] for m in ("Current","Other") for k in ("light","open","reset")},restart={p:0 for p in POSES})
        observation["different"]["whole_shop"]=0
        inspect(observation)
        for name,frame,count in [("different","open_street",0),("different","whole_shop",1000),
                                 ("restart","open_corner",450),("mark","Current_reset",[4.,5.]),("mark","Other_open",[1.,1.])]:
            bad=deepcopy(observation)
            bad[name][frame]=count
            with self.assertRaises(ValueError):inspect(bad)

    def test_gallery(self):
        groups={mode:{k:(mode+k,{}) for k in POSES} for mode in ("Current","Original","Other")}
        items=cards(str,groups)
        rows=[dict(name=n) for n in ("Nine houses","Cottages and houses","Worn plaster")]
        for _ in range(2):place(rows,items)
        self.assertEqual([k["name"] for k in rows],["Nine houses",*TITLES,"Cottages and houses"])
        self.assertEqual(len({next(iter(card["views"].values())) for card in items}),len(TITLES))
        self.assertEqual(items[0]["installed"]["Brickwork"],"Otherwhole_detail")
        self.assertEqual(items[2]["installed"]["Plaster"],"Originalwhole_detail")
        with self.assertRaises(ValueError):place(rows+[items[0]],items)


if __name__=="__main__":unittest.main()
