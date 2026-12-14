"""Frame timestamps use fixed simulation steps and elapsed wall time."""
import unittest
from satchel_perf import elapsed,compare,ORDER


class Window(unittest.TestCase):
    def test_wrap(self):
        data=[(f"2026.12.14-06.09.0{i}:013",str(f),"a") for i,f in enumerate([958,18,78,138])]
        self.assertAlmostEqual(elapsed(data,958),16.667)
        with self.assertRaises(ValueError):elapsed(data,957)
        data[3]=(data[2][0],"138","a")
        with self.assertRaises(ValueError):elapsed(data,958)

    def test_pairs(self):
        rows={k:dict(runs=[dict(live=i,edp40=16.+i,edp90=18.-i) for i in line]) for k,line in ORDER.items()}
        self.assertEqual(compare(rows)["edp40"]["pairedDeltas"],[1.]*4)
        self.assertEqual(compare(rows)["edp90"]["pairedDeltas"],[-1.]*4)
        rows["Back"]["runs"][0]["live"]=0
        with self.assertRaises(ValueError):compare(rows)
