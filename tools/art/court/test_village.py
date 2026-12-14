"""Check the placement of Brodek's independent damage parts without Unreal or Blender."""
import json
import math
from pathlib import Path
import random
import unittest
import numpy as np
from village_check import check_changes,compare_windows,CAMERAS
from village_sections import SITES,WINDOW,PIER,STATES,area,divide


class TestSections(unittest.TestCase):
    def test_pivot_and_edge_numbering(self):
        root=Path(__file__).resolve().parents[3]/"data/maps/greybox_01"
        def house(filename,source):
            return next(r for r in json.loads((root/filename).read_bytes())[source] if r["id"]=="village_house_1")
        polygon=house("map.json","features")["polygon"]
        self.assertEqual(polygon[2:4],[[498,470],[486,470]])
        self.assertEqual(area(polygon),144)
        for site in SITES:
            lo=2*site.section
            self.assertTrue(lo<site.x0<lo+1<site.x1<lo+2)
        self.assertEqual([s.section for s in SITES],[1,3])
        casing=next(r for r in house("dressing.json","buildings")["entrances"] if r["side"]=="N")
        self.assertEqual(casing["cell"],[245,235])
        self.assertTrue(WINDOW.contains((498-(casing["cell"][0]*2+1),1.63)))
        self.assertFalse(PIER.contains((7,1.63)))

    def test_all_replacements_are_independent(self):
        self.assertEqual(STATES["Both"],(STATES["Chipped"][0],STATES["Open"][1]))
        self.assertEqual(STATES["Intact"][1],STATES["Chipped"][1])
        self.assertEqual(STATES["Intact"][0],STATES["Open"][0])
        self.assertEqual(STATES["Intact"][0],STATES["Glass"][0])
        self.assertEqual(len(set(STATES.values())),len(STATES))

    def test_partition_preserves_winding_channels_and_area(self):
        def p(x,z):
            return (x,z,x*.331-.186*z,z*.185+x*.019,1.)
        r=random.Random(278)
        inputs=[[(0,0),(8,0),(8,6)],[(8,0),(8,6),(0,0)],[(0,0),(0,6),(12,6)]]
        for site in SITES:
            inputs.append(site.rectangle[:3])
            inputs.append(site.rectangle[1:])
        inputs.extend([[(r.uniform(0,12),r.uniform(0,6)) for j in range(3)] for i in range(300)])
        for tri in inputs:
            remaining=[[p(*v) for v in tri]]
            inside=[]
            for site in SITES:
                result=[]
                for old in remaining:
                    outside,cut=divide(old,site)
                    result.extend(outside)
                    inside.extend(cut)
                    self.assertTrue(all(site.contains(v,1e-8) for t in cut for v in t))
                remaining=result
            for t in remaining+inside:
                self.assertGreater(area(t)*area(tri),0)
                for v in t:
                    self.assertLess(math.dist(v,p(*v[:2])),1e-7)
            self.assertAlmostEqual(sum(area(t) for t in remaining+inside),area(tri),places=6)


class TestWallChecks(unittest.TestCase):
    def setUp(self):
        self.blank=np.zeros((1080,1920,3),dtype=np.uint8)

    def test_correct_section_and_independent_replacements(self):
        frames={k:self.blank.copy() for k in STATES}
        for k in ("Chipped","Both"):
            frames[k][515:672,432:534]=100
        for k in ("Glass","Open","Both"):
            frames[k][503:648,1370:1430]=100
        stats=check_changes(frames)
        self.assertEqual(stats["Both"]["pier"],stats["Chipped"]["pier"])
        for broken in ("Intact","Both"):
            with self.assertRaisesRegex(ValueError,"Chipped"):
                check_changes(dict(frames,Chipped=frames[broken]))
        frames["Open"][:100]=90
        with self.assertRaisesRegex(ValueError,"outside"):
            check_changes(frames)

    def test_glass_changes_exclude_other_surfaces(self):
        original=self.blank.copy()
        for x in (129,238,749,867,1320,1412):
            original[525:675,x:x+51:2]=62
        result=compare_windows(original,self.blank)
        self.assertEqual(result["after"],0.)
        with self.assertRaisesRegex(ValueError,"grain"):
            compare_windows(original,original)
        self.blank[:,1525:1870]=75
        with self.assertRaisesRegex(ValueError,"surrounding"):
            compare_windows(original,self.blank)

    def test_capture_pairs(self):
        for state in ("Sage","Ochre","Source","Intact","Both"):
            self.assertEqual(CAMERAS[state][:5],("wall","house","game40","game90","game150"))
        for state in ("Open","Glass","Intact","Both"):
            self.assertEqual(CAMERAS[state][-2:],("reveal","inside"))
