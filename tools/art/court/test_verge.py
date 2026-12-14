"""Plant variations, map contact and scatter invariants. No editor required."""
import unittest
import numpy as np

from verge_masks import contacts,trampling,spray,X,Y,WIDTH,SIZE
from verge_check import quantities
from verge_project import MODELS,SPECIAL


class TestVerge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boxes=contacts()
        cls.wear=trampling(cls.boxes)

    def test_contact_at_seat_and_porch(self):
        self.assertEqual(len(self.boxes),11)
        for name,((x0,y0),(x1,y1)) in self.boxes.items():
            x=int(((x0+x1)/2-X)*SIZE/WIDTH)
            y=int(((y0+y1)/2-Y)*SIZE/WIDTH)
            self.assertEqual(self.wear[y,x],255,name)
        np.testing.assert_allclose(self.boxes["village_cottage/N/seat"],
                                   [[448.2995,573.115],[449.3725,573.467]])

    def test_contact_boundaries(self):
        # Clamped UVs outside the plots must never clear a strip across the map.
        self.assertFalse(self.wear[[0,-1],:].any() or self.wear[:,[0,-1]].any())
        self.assertGreater((self.wear==255).sum(),400)
        self.assertLess((self.wear>0).sum(),.006*SIZE**2)
        self.assertTrue(np.any((self.wear>10)&(self.wear<240)))

    def test_stable_sprays_and_bare_tips(self):
        atlas=[spray(i,512) for i in range(4)]
        self.assertEqual(len({a.tobytes() for a in atlas}),4)
        for i,a in enumerate(atlas):
            np.testing.assert_array_equal(a,spray(i,512))
            self.assertFalse(a[[0,-1],:,0].any() or a[:,[0,-1],0].any())
            self.assertLess((a[:,:,0]>0).mean(),.68)
        self.assertLess(atlas[3][:,:,2].mean(),atlas[0][:,:,2].mean()*.15)

    def test_scatter_cannot_drop_grass(self):
        sample=("Map view: dressing 1179 objects: hedge_mass 1123 hedge_standard 56\n"
                "Map view: ground cover 691228 clumps: grass_rough 682739 grass_verge 8489")
        self.assertEqual(quantities(sample)[0]["hedge_mass"],1123)
        with self.assertRaises(ValueError):
            quantities(sample.replace("682739","682738"))
        with self.assertRaises(ValueError):
            quantities(sample.replace("hedge_mass","shrub"))

    def test_package_boundary(self):
        self.assertEqual(len(MODELS),11)
        self.assertEqual(len(SPECIAL),11)
        for key in SPECIAL:
            self.assertRegex(key,r"^Content/Environment/Dressing/Meshes/SM_(hedge_[0-6]|tussock_0|grass_[0-2])\.uasset$")


if __name__=="__main__":
    unittest.main()
