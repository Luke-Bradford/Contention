"""Stress the assignment of visible choices with shuffled load order and partial rosters."""
from collections import Counter
from random import Random
import json
import unittest

from bank_plots import LOTS,resolve,spaced
from march_cast import assign,KITS


class RepeatedModels(unittest.TestCase):
    def test_long_street_after_cache_eviction(self):
        numbers=list(range(4096))
        lots=[resolve(i) for i in numbers]
        for a,b in zip(lots,lots[1:]):
            self.assertNotEqual(a.house.canopy,b.house.canopy)
            self.assertNotEqual(a.stack_x,b.stack_x)
            self.assertNotEqual(a.house.name,b.house.name)
        for a,b in zip(lots,lots[2:]):
            self.assertNotEqual(a.house.name,b.house.name)
        for p in lots:
            self.assertTrue(set(p.house.planters).isdisjoint(p.house.shutters))
        Random(466).shuffle(numbers)
        spaced.cache_clear()
        for i in numbers:
            self.assertEqual(lots[i],resolve(i))
        self.assertGreater(spaced.cache_info().misses,spaced.cache_info().maxsize)

    def test_nine_houses_without_colour(self):
        # A monochrome view must still have clues at both roof and entrance level.
        parcels=[resolve(i) for i in LOTS]
        silhouettes={(p.house.canopy,p.stack_x,bool(p.dormer_x)) for p in parcels}
        self.assertEqual(len(silhouettes),len(parcels))
        self.assertLess(len({p.house.name for p in parcels}),len(parcels))
        for a in parcels:
            for b in parcels:
                if a.no>=b.no or a.house.name!=b.house.name:continue
                self.assertNotEqual((a.house.shutters,a.house.planters),(b.house.shutters,b.house.planters))
        for a,b in zip(parcels,parcels[1:]):
            self.assertNotEqual(a.weather,b.weather)

    def test_reloading_cosmetics_in_batches(self):
        people=list(map(str,range(4096)))
        Random(466).shuffle(people)
        for team,kits in KITS.items():
            roster=assign(team,people)
            self.assertEqual(roster,assign(team,reversed(people)))
            data=json.loads(json.dumps(roster))
            self.assertEqual(data,assign(team,people[1::3],data))
            larger=assign(team,[*people,"new"],data)
            for k in people:
                self.assertEqual(roster[k],larger[k])
            loads=Counter(r["kit"] for r in roster.values())
            self.assertEqual(set(loads),set(kits))
            self.assertLessEqual(max(loads.values())-min(loads.values()),1)
            # The three physical loads repeat. Weather and cut must vary within each.
            for kit,n in loads.items():
                finishes={(tuple(r["cut"]),tuple(r["weather"])) for r in roster.values() if r["kit"]==kit}
                self.assertGreater(len(finishes),.99*n)
