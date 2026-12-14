import unittest
import numpy as np

from patrol_atlas import check


class Packing(unittest.TestCase):
    def setUp(self):
        self.tri = np.array([[.1,.1],[.2,.1],[.1,.2]])

    def test_separate_patches(self):
        check(np.array([self.tri,self.tri+.5]))

    def test_overlapping_glove(self):
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            check(np.array([self.tri,self.tri+.01]))

    def test_collapsed_pack_edge(self):
        with self.assertRaisesRegex(ValueError,'Collapsed'):
            check(np.array([self.tri,np.zeros((3,2))]))


if __name__=='__main__':
    unittest.main()
