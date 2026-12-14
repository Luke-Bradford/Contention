"""Neighbour constraints on fixed survey numbers, independent of draw order."""
from dataclasses import asdict,replace
import json
from random import Random
import unittest
from unittest.mock import patch
import bank_plots
from bank_plots import row,resolve,spaced,seed
from bank_roof import addition
from bank_check import verify_slots
from lane_garden import choose,build


class Street(unittest.TestCase):
    def test_opening_identity_and_attachment(self):
        book={}
        count=0
        for p in row():
            key=p.house.address
            parts=[]
            for name,ns in (("box",p.house.planters),("leaves",p.house.shutters)):
                for n in ns:
                    parts.append(dict(opening=n,id=f"{key}/W/{n}/{name}",object=str(count),
                                      intersects_shell=True))
                    count+=1
            book[key]=dict(plot=json.loads(json.dumps(asdict(p))),fittings=parts)
        report=dict(addresses=book,individual=count,cumulative=count)
        verify_slots(report)
        first,second,*_=book["study/bank/39"]["fittings"]
        for change in (dict(id=second["id"]),dict(object=second["object"]),
                       dict(opening=second["opening"]),dict(intersects_shell=False)):
            with patch.dict(first,change),self.assertRaises(ValueError):
                verify_slots(report)
        with patch.dict(report,cumulative=count-1),self.assertRaises(ValueError):
            verify_slots(report)

    def test_loaded_alone_after_infill(self):
        numbers=list(range(-64,192))
        before={i:resolve(i) for i in numbers}
        Random(713).shuffle(numbers)
        spaced.cache_clear()
        self.assertEqual({i:before[i] for i in numbers[::3]},{i:resolve(i) for i in numbers[::3]})
        self.assertEqual(before,{i:resolve(i) for i in reversed(numbers)})
        self.assertNotEqual(resolve(36),resolve(36,"different street"))

    def test_repainting_cannot_move_roof_or_objects(self):
        expected=row()
        def change(k,c):
            return seed(k,c+"/repaint" if c=="paint" else c)
        with patch("bank_plots.seed",change):
            for lot in expected:
                changed=resolve(lot.no)
                self.assertNotEqual(changed.house.paint,lot.house.paint)
                self.assertEqual(lot,replace(changed,house=replace(changed.house,paint=lot.house.paint)))

    def test_spacing_and_independent_fittings(self):
        for street in ("study/bank","study/other"):
            lots=[resolve(i,street) for i in range(512)]
            self.assertEqual(len({l.house.name for l in lots}),7)
            for name in {l.house.name for l in lots}:
                self.assertEqual(len({l.house.canopy for l in lots if l.house.name==name}),3)
            for a,b,c in zip(lots,lots[1:],lots[2:]):
                self.assertEqual(len({p.house.name for p in (a,b,c)}),3)
                self.assertNotEqual(a.house.canopy,b.house.canopy)
                self.assertNotEqual(a.weather,b.weather)
                self.assertNotEqual(a.stack_x,b.stack_x)
                self.assertGreater(b.position[1]-a.position[1],9.02)
                self.assertFalse(set(a.house.planters)&set(a.house.shutters))
                self.assertFalse(a.house.shutters and a.house.trained_vine)
                if a.dormer_x:
                    self.assertFalse(a.house.lights)
                    self.assertGreater(abs(a.dormer_x-a.stack_x),1.94)
        with self.assertRaises(ValueError):
            spaced("test",5,"other",3,2)

    def test_control_and_actual_geometry(self):
        old,now=row(True),row()
        self.assertEqual([l.position for l in old],[l.position for l in now])
        self.assertEqual([l.house for l in old[:3]]*3,[l.house for l in old])
        self.assertEqual(len({l.house for l in now}),9)
        self.assertEqual(len({l.house.name for l in now}),7)
        self.assertEqual({l.wide for l in now if l.dormer_x},{True,False})
        for a in now:
            extra=addition(a)
            self.assertEqual("loft" in extra.tags,bool(a.dormer_x))
            self.assertEqual("gable" in extra.tags,a.boarded)
            x,y,_=a.position
            edge=(a.no-35)*12.5-2.223
            g=choose(a.house.address)
            garden=build(g,x,y+3.024,(edge+.09,edge+12.41))
            self.assertTrue(garden.faces)
            self.assertGreater(x-g.setback,-9.47)
