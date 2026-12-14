"""Visual independence of parked neighbours and saved appearances."""
from collections import Counter
from itertools import pairwise, permutations
import json
from random import Random
import unittest

from fleet_livery import IDS, finish, roster
from fleet_parking import arrange, matches


def palette(records):
    return {k:(row["coat"],row["load"]) for k,row in records.items()}


class Parking(unittest.TestCase):
    def test_shop(self):
        self.assertEqual(arrange(IDS,pairwise(IDS)),roster())
        self.assertEqual(arrange(IDS,[]),roster())
        for bad in [[("11","11")],[("missing","22")],[("32","new")]]:
            with self.assertRaises(ValueError):arrange(IDS,bad)

    def test_same_group_in_another_order(self):
        ids=list(map(str,range(18)))
        base=roster(ids)
        # Pick a deliberate full match across the opening two bays.
        initial=palette(base)
        order=sorted(ids,key=initial.get)
        self.assertEqual(initial[order[0]],initial[order[1]])
        edges=list(pairwise(order))
        improved=arrange(ids,edges)
        pairs=palette(improved)
        self.assertEqual(Counter(initial.values()),Counter(pairs.values()))
        self.assertLess(sum(pairs[a]==pairs[b] for a,b in edges),
                        sum(initial[a]==initial[b] for a,b in edges))
        self.assertEqual(improved,arrange(reversed(ids),edges+[(b,a) for a,b in reversed(edges)]))
        for k,row in improved.items():
            self.assertEqual(row["film"],base[k]["film"])
            self.assertEqual(row,finish(k,*pairs[k]))

    def test_reload_and_arrivals(self):
        ids=list(map(str,range(24)))
        shuffled=ids[:]
        Random(177).shuffle(shuffled)
        previous=arrange(ids,pairwise(shuffled))
        snapshot=json.dumps(previous,sort_keys=True)
        self.assertEqual(arrange(ids,pairwise(ids),previous),previous)
        present=ids[::2]+["new","also new"]
        result=arrange(present,pairwise(present),json.loads(snapshot))
        self.assertEqual({k:result[k] for k in previous},previous)
        self.assertEqual(set(result),set(present)|set(ids))
        self.assertEqual(json.dumps(previous,sort_keys=True),snapshot)
        self.assertEqual(result,arrange(ids,pairwise(ids),result))

    def test_unavoidable_match(self):
        fixed={k:finish(k,"sage","bare") for k in ("31","32")}
        row=["31","32","33"]
        result=arrange(row,pairwise(row),fixed)
        self.assertEqual({k:result[k] for k in fixed},fixed)
        self.assertEqual(palette(result)["31"],palette(result)["32"])
        self.assertNotEqual(result["33"]["coat"],"sage")
        self.assertNotEqual(result["33"]["load"],"bare")

    def test_priority(self):
        coat=("sage","bare")
        similar=[("sand","rolls"),("sage","rolls"),("sand","bare"),coat]
        costs=[matches(coat,p) for p in similar]
        self.assertEqual(len(set(costs)),4)
        self.assertEqual(costs,sorted(costs))
        for a,b in permutations(similar,2):
            self.assertEqual(matches(a,b),matches(b,a))


if __name__=="__main__":unittest.main()
