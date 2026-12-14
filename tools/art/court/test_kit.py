"""Character tests independent of Blender, Unreal and the private captures."""
from collections import Counter
from pathlib import Path
import re
import unittest
import numpy as np
from kit_cloth import SPINE,build
from kit_check import POSES,DEPLOY,binding,pack,step,shot
from pack_choices import choose,model,LOADS,DYES,KEYS


class Clothing(unittest.TestCase):
    def test_individual_identity(self):
        group=choose(KEYS)
        self.assertEqual(group,choose(reversed(KEYS)))
        self.assertEqual({r["dye"] for r in group.values()},set(DYES))
        self.assertEqual({r["load"] for r in group.values()},set(LOADS))
        self.assertEqual(choose([]),{})
        with self.assertRaises(ValueError):
            choose(["same","same"])
        many=choose(f"member{i:03}" for i in range(96))
        self.assertTrue(all(0<r["dust"]<1 and 0<=r["offset"]<=1 for r in many.values()))
        for i in range(0,96,3):
            batch=list(many.values())[i:i+3]
            self.assertEqual({r["dye"] for r in batch},set(DYES))
            self.assertEqual({r["load"] for r in batch},set(LOADS))

    def test_outer_layers(self):
        plain,roll,cover=(model(k) for k in ("plain","roll","cover"))
        self.assertEqual(roll.points[:len(plain.points)],plain.points)
        self.assertIn("shroud",cover.labels)
        self.assertFalse({"bag","buckle","cinch","lid","tail"} & set(cover.labels))
        self.assertGreater(max(z for x,y,z in roll.points),max(z for x,y,z in plain.points)+75)
        for pattern in (roll,cover,plain):
            uv=np.asarray([uv for _,uv,_ in pattern.faces])
            self.assertTrue((uv>.009).all() and (uv<.991).all())
            self.assertGreater(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).min(),1.e-9)

    def test_closed(self):
        for level in range(3):
            m=build(level)
            pts=np.array(m.points)
            edges=Counter()
            for ids,uv,_ in m.faces:
                for a,b in zip(ids,ids[1:]+ids[:1]):
                    edges[(a,b)]+=1
                self.assertEqual(len({m.bones[i] for i in ids}),1)
            self.assertTrue(all(n==1 and edges[b,a]==1 for (a,b),n in edges.items()))
            p=pts[[f[0] for f in m.faces]]
            self.assertTrue((np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>.001).all())
            uv=np.asarray([f[1] for f in m.faces],np.float16).astype(float)
            self.assertGreater(uv.min(),0)
            self.assertLess(uv.max(),1)
            self.assertGreater(np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).min(),1.e-9)

    def test_repeat(self):
        for level,count in enumerate((5116,672,166)):
            m=build(level)
            self.assertEqual(m.points,build(level).points)
            self.assertEqual(m.faces,build(level).faces)
            self.assertEqual(len(m.faces),count)
            self.assertEqual(sum(m.triangles.values()),count)
            self.assertEqual(set(m.bones),{SPINE,"pelvis"} if level<2 else {SPINE})
            for label,bone in zip(m.labels,m.bones):
                self.assertEqual(bone,"pelvis" if label in ("belt","hem","pocket tab") else SPINE)

    def test_fit(self):
        for level in range(3):
            m=build(level)
            def select(key):
                return np.array([p for p,k in zip(m.points,m.labels) if k==key])
            bag=select("bag")
            self.assertLess(bag[:,1].min(),157)
            self.assertGreater(bag[:,2].max(),1360)
            yoke=select("yoke")
            for side in (-1,1):
                self.assertGreater(yoke[side*yoke[:,0]>20,2].max(),1500)
            if level<2:
                belt=select("belt")
                self.assertGreater(belt[belt[:,0]<0,1].max()-belt[belt[:,0]>0,1].max(),12)

    def test_bindings(self):
        start=dict(mesh="/Game/Units/Soldiers/SK_Soldier_adc_0.SK_Soldier_adc_0",physics="body",skeleton="people",
                   lods=3,slots=dict(Face="unchanged",Kit="/Game/Units/Materials/MI_SoldierKit_adc.MI_SoldierKit_adc"))
        new=dict(start,slots=dict(start["slots"],Kit="/Game/Bench/Field/Kit/M_ADCWornCloth.M_ADCWornCloth"))
        binding(start,new)
        for bad in (start,dict(new,physics="clone"),dict(new,lods=2),dict(new,skeleton="new rig"),
                    dict(new,slots=dict(new["slots"],Face="missing"))):
            with self.assertRaises(ValueError):
                binding(start,bad)

    def test_schedule(self):
        here=Path(__file__).parent
        for deploy,plan,file in [(False,POSES,"kit.ps1"),(True,DEPLOY,"kit_deploy.ps1")]:
            script=(here/file).read_text().split("$poses=[ordered]@{",1)[1].split("}",1)[0]
            self.assertEqual(tuple(re.findall(r'(?m)^ +([A-Za-z0-9]+)="',script)),plan)
            for i,k in enumerate(plan,1):
                self.assertEqual(shot(here,k,True,deploy).name,f"Control_{i:02}_{k}.png")
                self.assertEqual(shot(here,k,False,deploy).name,f"Kit_{i:02}_{k}.png")

    def test_stale_or_misaligned(self):
        blank=np.zeros((1080,1920,3),np.uint8)
        sample=blank.copy()
        sample[417:785,632:947]=245
        pack(sample,blank)
        step(sample,blank)
        for check in (pack,step):
            with self.assertRaises(ValueError):
                check(sample,sample)
        sample[410:800,1370:1630]=123
        with self.assertRaises(ValueError):
            pack(sample,blank)
