"""The visual ride cannot change travel, lose contact through pitch or oscillate at rest."""
import math
import unittest
from suspension import RIDES,Pitch,crossing


class Suspension(unittest.TestCase):
    def test_pitch_and_recovery(self):
        for ride in RIDES.values():
            frames=list(crossing(ride,3.22))
            self.assertEqual(len(frames),180)
            self.assertEqual(frames[0],(0.,0.,0.))
            self.assertGreater(math.degrees(frames[29][2]),1.)
            self.assertLess(math.degrees(frames[109][2]),-1.)
            self.assertGreater(max(x[2] for x in frames[120:]),0.)
            self.assertLess(abs(math.degrees(frames[-1][2])),.01)
            self.assertAlmostEqual(frames[-1][0],10.)
            self.assertAlmostEqual(frames[-1][1],0.)
            self.assertLessEqual(max(abs(x[2])*1.61 for x in frames),ride.travel+1.e-6)
            self.assertTrue(all(abs(row[0]-10)<1.e-6 for row in frames[120:]))

    def test_sample_rate(self):
        for ride in RIDES.values():
            ref=list(crossing(ride,3.22,30))
            for rate in (60,120):
                fast=list(crossing(ride,3.22,rate))
                for a,b in zip(ref,fast[rate//30-1::rate//30],strict=True):
                    for u,v in zip(a,b):
                        self.assertAlmostEqual(u,v,places=5)

    def test_reverse_and_reset(self):
        for ride in RIDES.values():
            p=Pitch()
            self.assertLess(p.advance(ride,-2.,.25,3.22),0.)
            prev=p.angle
            self.assertEqual(p.advance(ride,60.,0,3.22),prev)
            self.assertEqual(Pitch().advance(ride,0.,.1,3.22),0.)
            for a,dt,l in [(0.,-.1,3.),(float('nan'),0,3.),(1.,0.,0.)]:
                with self.assertRaises(ValueError):
                    Pitch().advance(ride,a,dt,l)


if __name__=="__main__":
    unittest.main()
