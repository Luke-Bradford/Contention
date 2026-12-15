"""Extra tests for the private gallery and terrain profiles."""
import unittest
from vale_plan import MAIN,WEST,height,pairs
from vale_gallery import check_draws,profile


class ValeGallery(unittest.TestCase):
    def test_refuse_substitute(self):
        line='Map view: building church (church, 3 floors, state 0): '
        check_draws(line+'run-20 model',['church'])
        with self.assertRaises(ValueError):
            check_draws(line+'40 windows, 4 entrances',['church'])

    def test_profiles(self):
        valley=profile([[0,532],[1023,532]])
        self.assertAlmostEqual(max(p[2] for p in valley),34,places=1)
        self.assertEqual(min(p[2] for p in valley),0)
        self.assertGreater(height(320,536),height(481,532))
        for road,limit in [(MAIN,.10),(WEST,.13)]:
            samples=profile(road)
            self.assertEqual(samples[0][:2],road[0])
            self.assertEqual(samples[-1][:2],road[-1])
            for a,b in pairs(samples):
                length=b[3]-a[3]
                self.assertGreater(length,0)
                self.assertLess(abs(b[2]-a[2])/length,limit)
