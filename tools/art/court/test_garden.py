"""Private scene assembly must be independent of placement order and unrelated choices."""
import unittest
from dataclasses import replace
from lane_garden import choose,build
from rose_row import LOTS,plot


class Gardens(unittest.TestCase):
    def test_permanent_addresses(self):
        keys=["street/"+str(i) for i in range(250)]
        settings={k:choose(k) for k in keys}
        self.assertEqual({k:choose(k) for k in ("street/extra",*reversed(keys)) if k in settings},settings)
        self.assertEqual(len({v.paving for v in settings.values()}),3)
        self.assertEqual(len({v.boundary for v in settings.values()}),4)
        self.assertEqual(len({v.finish for v in settings.values()}),4)
        for offset in range(1,16):
            repeats=sum(settings[a].boundary==settings[b].boundary for a,b in zip(keys,keys[offset:]))
            self.assertLess(repeats/len(keys[offset:]),.45)

    def test_gate_clear_and_plants_independent(self):
        for no in LOTS:
            g=choose(plot(no).address)
            data=build(g,0.,0.,(-4.,6.))
            self.assertTrue(data.faces)
            bare=build(replace(g,pots=0),0.,0.,(-4.,6.))
            self.assertEqual(bare.points,data.points[:len(bare.points)])
            self.assertEqual(bare.faces,data.faces[:len(bare.faces)])
            for x,y,z in data.points:
                if z>.25 and abs(x+g.setback)<.5:
                    self.assertGreater(abs(y),g.width/2)
            self.assertEqual(data.points,build(g,0.,0.,(-4.,6.)).points)


if __name__=="__main__":
    unittest.main()
