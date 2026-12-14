import unittest
from bank_plots import LOTS,row,spaced
from eaves_check import cottage


class CottageStudy(unittest.TestCase):
    def test_stable_order(self):
        plots=[31,33,36,39]
        self.assertEqual([no for no in LOTS if cottage(no)],plots)
        spaced.cache_clear()
        self.assertEqual([no for no in reversed(LOTS) if cottage(no)],plots[::-1])
        self.assertFalse(any(cottage(no) and cottage(no+1) for no in range(500)))

    def test_valid_fittings(self):
        self.assertFalse(any(p.house.trained_vine for p in row() if cottage(p.no)))
