"""Check address identity and its independence from capture order or gameplay."""
import random
import unittest

import lane
import urban
import variation
from test_proof import parts


class TestPlacement(unittest.TestCase):
    def test_window_order_and_identity(self):
        before=random.getstate()
        item=variation.address("district/parcel_4")
        original=item.windows(2,3).random()
        for j in reversed(range(12)):
            item.windows(2,j).random()
        self.assertEqual(original,item.windows(2,3).random())
        self.assertNotEqual(original,item.windows(1,3).random())
        self.assertEqual(variation.address(item.key),item)
        self.assertEqual(before,random.getstate())

    def test_adjacent_choices_and_rebuild(self):
        keys=[f"row/plot{i}" for i in range(128)]
        choices=list(variation.street(keys))
        for a,b in zip(choices,choices[1:]):
            self.assertNotEqual(a.roof,b.roof)
            self.assertNotEqual(a.palette,b.palette)
            self.assertNotEqual(a.balcony,b.balcony)
        # A recorded choice must reproduce by itself after a map reorder.
        self.assertEqual(choices,[variation.address(s.key) for s in choices])
        self.assertEqual(len({s.tint for s in choices}),len(choices))

    def test_shared_masonry_and_unique_details(self):
        examples=list(variation.street([f"works/id{i}" for i in (21,23,30,37)]))
        self.assertEqual(len({s.palette for s in examples}),4)
        self.assertEqual(len({s.roof for s in examples}),3)
        self.assertEqual(len({s.balcony for s in examples}),3)
        geometry=[parts(lambda m:lane.tenement(m,s)) for s in examples]
        for example in geometry[1:]:
            self.assertEqual([p for p in example if p[0]=="Returns"],
                             [p for p in geometry[0] if p[0]=="Returns"])
            self.assertNotEqual(example,geometry[0])
        for fn in (lane.shops,lane.works,lane.ground):
            self.assertEqual(parts(fn),parts(fn))

    def test_driveways_do_not_cross_facades(self):
        x=urban.open_strips(0,100,35,4,[(12,33,20,45),(36,52,55,62),(73,32,79,34)])
        self.assertEqual(x,[(0,10.5),(21.5,71.5),(80.5,100)])
        self.assertEqual(urban.open_strips(0,10,5,1,[(0,0,10,10)],True),[])
