"""Fit, gauge, placement and private recovery checks for Brodek's civilian test."""
from unittest import TestCase
from unittest.mock import Mock,patch
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from field_snapshot import ROOT,CORE,digest
from saloon_check import choices,read,HIGH,POSES,FRONT,appearance
import saloon_project as project
import verge_project
from saloon_kit import AXLES,TRACK,TYRE,ARCH,arch_z,rack,waist,channels,LOAD_THRESHOLD
from shed_kit import HASH


def samples(x,y):
    a,b,c,scale=HASH
    return {key:(((i*x-j*y)*scale%1)*c)%1 for key,(i,j) in channels(a,b).items()}


class TestSaloon(TestCase):
    def test_reject_uniform_paint_and_wrong_rack(self):
        appearance("farm",(54,72,63),19100)
        appearance("street",(131,127,103),42)
        appearance("drive",(98,52,39),23)
        appearance("wreck",(42,47,53),87)
        appearance("farm",(27,44,50),20635)
        appearance("street",(189,178,151),2)
        appearance("drive",(42,18,20),0)
        appearance("wreck",(84,78,68),31)
        for wrong in (("farm",(54,72,63),38),("street",(54,72,63),2),
                      ("drive",(98,52,39),19100),("wreck",(131,127,103),87)):
            with self.assertRaises(ValueError):
                appearance(*wrong)

    def test_existing_slice_assignments(self):
        game=read(ROOT/CORE[4])
        seed=read(ROOT/CORE[5])["seed"]
        plan=choices(game,seed)
        self.assertEqual(choices({"features":list(reversed(game["features"]))},seed),plan)
        self.assertEqual(len(plan),5)
        self.assertEqual(plan["village_car_yard"][0],"mpv")
        self.assertEqual(plan["village_car_burnt"][:2],("saloon","husk"))
        parked={k:v[4] for k,v in plan.items() if v[:2]==("saloon","parked")}
        self.assertEqual(parked,{"village_car_street":.379,"village_car_drive":.816,"farm_car":.92})
        variation={k:samples(*plan[k][2:4]) for k in parked}
        self.assertEqual({k:round(v["paint"],3) for k,v in variation.items()},parked)
        self.assertEqual([k for k,v in variation.items() if v["load"]>=LOAD_THRESHOLD],["farm_car"])
        self.assertEqual([k for k,v in variation.items() if v["care"]>.75],["village_car_drive"])

    def test_roof_load_and_wear_can_vary_within_one_colour(self):
        # Cover each pure paint (exclude blended colours), high and low care,
        # and both load options. A single value for all three would fail.
        groups={paint:set() for paint in ("ivory","red","blue")}
        for x in range(0,1024,11):
            for y in range(0,1024,7):
                s=samples(x,y)
                p=s["paint"]
                hue="ivory" if p<.447 else "red" if .697<p<.829 else "blue" if p>.913 else None
                if hue and (s["care"]<.326 or s["care"]>.785):
                    groups[hue].add((s["care"]>.785,s["load"]>=LOAD_THRESHOLD))
        for options in groups.values():
            self.assertEqual(len(options),4)

    def test_both_wheel_wells_clear_the_tyre(self):
        self.assertTrue(2.48<AXLES[1]-AXLES[0]<2.56)
        self.assertLess(TRACK/2+.093,.835)
        for x in AXLES:
            for i in range(-32,33):
                dx=i*TYRE/32
                skin=arch_z(x+dx)
                self.assertGreater(skin,TYRE+(TYRE**2-dx**2)**.5+.05)
                self.assertLess(skin,waist(x+dx))
            self.assertAlmostEqual(arch_z(x+ARCH),arch_z(x-ARCH),places=6)

    def test_carrier_has_slats_and_clamps_above_glass(self):
        b=Mock()
        rack(b)
        layers=[args[-1] for op,args,kw in b.method_calls]
        self.assertEqual(set(layers),{"Carrier","Cedar","Tie"})
        self.assertEqual(layers.count("Cedar"),5)
        for op,args,_ in b.method_calls:
            if op=="box":
                self.assertGreater(args[0][2],1.31)
                self.assertLess(args[1][2],1.69)

    def test_order_and_asset_names(self):
        self.assertEqual(len(set(POSES)),30)
        self.assertEqual(len(HIGH),6)
        for k in FRONT:
            self.assertIn(k+"Sun",POSES)
            self.assertIn(k+"Rear",POSES)
        with self.assertRaises(ValueError):
            project.asset("../other")
        self.assertNotEqual(*project.ASSETS)

    def test_fresh_import_recovery_and_signed_replay(self):
        with TemporaryDirectory(dir=ROOT/"Saved") as tmp:
            root=Path(tmp)
            field=root/"Field"
            work=field/"Saloon"
            trial=work/"Trial"
            paths=[trial/f for f in project.ASSETS]
            for p in paths:
                p.parent.mkdir(parents=True)
                p.write_text(p.stem)
            stock={k:[digest(trial/k)] for k in project.ASSETS}
            (work/"copy.json").write_text(json.dumps(stock))
            with patch.multiple(project,FIELD=field,WORK=work,COPY=trial):
                with self.assertRaises(RuntimeError):
                    project.stage("hold")
                (root/"Editor.lock").mkdir()
                project.stage("control")
                project.stage("hold")
                self.assertFalse(any(p.exists() for p in paths))
                project.stage("recover")
                self.assertTrue(all(p.read_text()==p.stem for p in paths))
                project.stage("hold")
                for p in paths:
                    p.write_text("private_"+p.stem)
                (work/"sources.json").write_text(json.dumps({str(p):digest(p) for p in paths}))
                project.stage("control")
                self.assertTrue(all(p.read_text()==p.stem for p in paths))
                project.stage("recover")
                self.assertTrue(all(p.read_text()=="private_"+p.stem for p in paths))
                paths[-1].write_text("unrecognised")
                with self.assertRaises(ValueError):
                    project.stage("control")
                self.assertTrue(all(p.exists() for p in paths))

    def test_removed_worktree_needs_matched_source_before_repin(self):
        with TemporaryDirectory(dir=ROOT/"Saved") as tmp:
            folder=Path(tmp)
            prior=folder/"prior.json"
            prior.write_text(json.dumps({"source":str(folder/"removed")}))
            (folder/CORE[0]).write_bytes(b"Diverged\r\n")
            with patch.object(verge_project,"ROOT",folder):
                with self.assertRaisesRegex(ValueError,"retained source"):
                    verge_project.apply_build(folder,folder,prior)
                with patch("verge_project.subprocess.check_output",return_value=b"Before\n"):
                    with self.assertRaisesRegex(ValueError,"Recheck presentation contract"):
                        verge_project.apply_build(folder,folder,prior,"1234567")
                self.assertFalse((folder/"runtime.json").exists())
