"""Stable choices, UV shift inputs, accessories and capture coverage without UE."""
from unittest import TestCase
from unittest.mock import Mock,patch
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from field_snapshot import ROOT,CORE
from field_check import read
from shed_project import MODELS,ASSETS,FIRST
import shed_project
from shed_check import PLOTS,POSES,choices
from shed_kit import HASH,address,fittings


class TestSheds(TestCase):
    def test_assignments_survive_reordering_and_other_plots(self):
        game=read(ROOT/CORE[4])
        seed=read(ROOT/CORE[5])["seed"]
        all_plots=choices(game,seed)
        self.assertEqual(set(all_plots),set(PLOTS))
        self.assertEqual([all_plots[key][0] for key in PLOTS],[0,0,2,2,1])
        for i,j in ((0,1),(2,3)):
            self.assertEqual({all_plots[PLOTS[k]][2] for k in (i,j)},{"Rack","Stack"})
        for f in reversed(game["features"]):
            if f["id"] in PLOTS:
                self.assertEqual(choices({"features":[f]},seed),{f["id"]:all_plots[f["id"]]})

    def test_mask_sides_survive_unreal_single_precision(self):
        a,b,c,scale=HASH
        for f in read(ROOT/CORE[4])["features"]:
            if f["id"] in PLOTS:
                x,y=np.mean(f["polygon"],axis=0)
                coeff=np.float32([a*scale/100,b*scale/100])
                phase=np.dot(np.float32([100*x,-100*y]),coeff)
                gpu=(phase%np.float32(1)*np.float32(c))%np.float32(1)
                self.assertLess(abs(address(x,y)-gpu),.003)
                self.assertGreater(abs(gpu-.5),.04)
                self.assertEqual(address(x,y)>=.5,gpu>=.5)

    def test_alternative_parts_repeat_and_fit(self):
        for n in range(4):
            a,b=Mock(),Mock()
            fittings(a,n)
            fittings(b,n)
            self.assertEqual(a.method_calls,b.method_calls)
            if n in (1,3):
                self.assertFalse(a.method_calls)
                continue
            layers=set()
            ends=[]
            for method,args,kw in a.method_calls:
                self.assertFalse(kw)
                layers.add(args[3] if method=="tube" else args[-1])
                if method=="loft":
                    for ring in args[0]:
                        self.assertLessEqual(np.max(np.abs(np.array(ring)[:,:2])),1.30)
                    ends.append(len(args[0][-1]))
            self.assertEqual(layers,{"Stack","Rack"})
            if n==0:
                self.assertGreater(len(ends),70)
                self.assertEqual(set(ends),{8,10})

    def test_contiguous_assets_and_views(self):
        self.assertEqual(len(set(POSES)),38)
        self.assertTrue(all(k[:-3] in POSES for k in POSES if k.endswith("Sun")))
        self.assertEqual(ASSETS[0],FIRST)
        self.assertEqual([name[-1] for name in MODELS],list("0123"))

    def test_repeat_control_only_swaps_signed_private_packages(self):
        with TemporaryDirectory(dir=ROOT/"Saved") as tmp:
            field=Path(tmp)/"Field"
            work=field/"Sheds"
            copy=work/"Trial"
            paths=[copy/f for f in ASSETS]
            paths[0].parent.mkdir(parents=True)
            paths[0].write_bytes(b"baseline")
            index={FIRST:[shed_project.digest(paths[0])]}
            (work/"copy.json").write_text(json.dumps(index))
            with patch.multiple(shed_project,FIELD=field,WORK=work,COPY=copy):
                with self.assertRaises(RuntimeError):
                    shed_project.stage("hold")
                (Path(tmp)/"Editor.lock").mkdir()
                shed_project.stage("control")
                shed_project.stage("hold")
                self.assertFalse(paths[0].exists())
                shed_project.stage("recover")
                self.assertEqual(paths[0].read_bytes(),b"baseline")
                shed_project.stage("hold")
                for p in paths:
                    p.write_text(p.name)
                signatures={str(p):shed_project.digest(p) for p in paths}
                (work/"sources.json").write_text(json.dumps(signatures))
                shed_project.stage("control")
                self.assertEqual(paths[0].read_bytes(),b"baseline")
                self.assertFalse(any(p.exists() for p in paths[1:]))
                shed_project.stage("recover")
                self.assertTrue(all(p.read_text()==p.name for p in paths))
                paths[-1].write_text("different")
                with self.assertRaises(ValueError):
                    shed_project.stage("control")
                self.assertTrue(all(p.exists() for p in paths))
