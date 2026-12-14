"""Protect the difference between design proposals and measured engine views."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gallery
import infantry_targets as targets
from current_infantry import CURRENT,decode,replace
from test_current_infantry import rows


class Targets(unittest.TestCase):
    def test_camera_scale(self):
        cam=dict(output_size=[1920,1080],fov_axis="horizontal",fov_h_deg=50,
                 screen_percentage=100,dynamic_resolution_mode=0,light_preset="overcast")
        for n,angle,expected in ((40,-42.1778,46),(90,-50,20)):
            m=dict(cam,height_above_ground_m=n,pitch_deg=angle)
            self.assertEqual(round(targets.footprint(n,m)),expected)
            for key,value in (("pitch_deg",-52),("fov_axis","vertical"),("slant_to_centre_m",n),
                              ("output_size",[2560,1440]),("screen_percentage",75)):
                with self.assertRaises(ValueError):
                    targets.footprint(n,{**m,key:value})

    def test_one_concept_survives_infantry_refresh(self):
        data=dict(review=dict(units=rows(CURRENT+("Transport",))))
        item=dict(name=targets.TITLE,scale=[40,90])
        for _ in range(2):
            targets.install(data,item)
            replace(data,rows(CURRENT))
        self.assertEqual(data["review"]["units"],[item,*rows(CURRENT+("Transport",))])
        data["review"]["units"].append(item)
        with self.assertRaises(ValueError):targets.install(data,item)

    def test_migration_and_rejected_input(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            original=dict(review=dict(units=rows(CURRENT)))
            (out/"gallery.html").write_text("Older __VERSION__")
            with patch.object(gallery,"HERE",out):
                gallery.publish(original,out)
            card={"name":targets.TITLE,"scale":[40,90]}
            with patch.object(targets,"card",return_value=card):
                targets.refresh(out)
                targets.refresh(out)
                doc=decode((out/"latest.js").read_bytes(),(gallery.HERE/"gallery.html").read_bytes())
                self.assertEqual(doc["review"]["units"],[card,*rows(CURRENT)])
                raw=(out/"latest.js").read_bytes()
                (out/"index.html").write_text("out of sync")
                with self.assertRaises(ValueError):targets.refresh(out)
                self.assertEqual(raw,(out/"latest.js").read_bytes())

    def test_published_inputs(self):
        sources=json.loads((gallery.HERE/"infantry_sources.json").read_text())
        for n in (40,90):
            self.assertIn(f"Rise{n}.png",sources)
            self.assertIn(f"../Bend/Shots/Individual/game{n}.json",sources)
        prompts=gallery.HERE/"infantry_prompts.json"
        self.assertEqual(targets.sha256(prompts.read_bytes()).hexdigest(),sources["prompts"])
        self.assertEqual({i["name"]+".png" for i in targets.read(prompts)["images"]},
                         {k for k in sources if "/" not in k and k!="prompts"})
