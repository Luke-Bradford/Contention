"""Fence family placement and silhouette tests independent of the editor."""
import unittest
from picket_form import STYLES,HALF,panel,select
from shed_kit import address


class TestPicket(unittest.TestCase):
    def test_split_boards_are_occasional(self):
        shapes=[len(p.poly) for p in panel(3) if p.kind=="pale"]
        self.assertGreater(shapes.count(6),len(shapes)//2)
        self.assertEqual(len(set(shapes)),3)

    def test_gate(self):
        for name,expected in [("e2_front_n",1),("e2_front_s",0),("w2_front_s",2),("w2_front_n",3)]:
            self.assertEqual(select("fence_plot_"+name,244),expected)

    def test_paired_joint(self):
        for i in range(len(STYLES)):
            posts=[p for p in panel(i) if p.kind=="post"]
            self.assertEqual(len(posts),2)
            for scale in (1,1.5,2,2**.5):
                for p in posts:
                    # Pivot-relative world offset keeps a half post six cm wide.
                    x=[(u-p.centre)*scale+(1-scale)*(u-p.centre) for u,v in p.poly]
                    self.assertAlmostEqual(max(x)-min(x),HALF)
                    self.assertAlmostEqual(min(map(abs,x)),0)
                    self.assertLess(min(v for u,v in p.poly),0)

    def test_board_spacing(self):
        for i,style in enumerate(STYLES):
            near=list(panel(i))
            far=list(panel(i,True))
            self.assertEqual(far,[p for p in near if p.kind!="nail"])
            boards=[p for p in far if p.kind=="pale"]
            self.assertEqual(len(boards),style.count)
            last=-1+HALF
            for p in boards:
                self.assertGreater(min(x for x,z in p.poly),last)
                last=max(x for x,z in p.poly)
                self.assertGreater(min(z for x,z in p.poly),.04)
                self.assertLess(max(z for x,z in p.poly)+.03,1.212)
            self.assertLess(last,1-HALF)

    def test_address(self):
        at=[(523,y) for y in (491.5,494,496.5,505.5,508,510,512.5)]
        def setup(xy):
            return [round((((p.seed+address(*xy))%1)*17.271)%1,3)
                    for p in panel(1) if p.kind=="pale"]
        a={k:setup(k) for k in at}
        self.assertEqual(a,{k:setup(k) for k in reversed(at)})
        self.assertEqual(len(set(tuple(v) for v in a.values())),len(at))
