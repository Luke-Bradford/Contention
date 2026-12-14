"""Check placement, geometry and persistence without Blender or the editor."""
import json
from math import dist
import unittest

from test_rose import survey
from rose_house import masonry,BASE
from rose_glass import area,locate,map_contact,pieces,register,silhouette,update
from rose_panel import batch


def world(pane,u=.38,v=.58,d=0):
    x,y,z=pane.at(u,v,d)
    return (BASE[0]+x,BASE[1]+y,z)


class TestSheets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc=survey()
        for i in (1,3):
            doc["walls"][i]["windows"].append(dict(kind="window",x=3.,sill=3.86,width=1.12,head=4.94))
        cls.model=masonry(doc)
        cls.panes=register(cls.model)

    def test_projection_on_every_wall_and_frame_rejection(self):
        walls=set()
        for number,group in self.panes.items():
            walls.add(self.model.panes[number]["wall"])
            for p in group:
                for u,v in ((.21,.92),(.64,.33),(.977,.017)):
                    self.assertEqual(map_contact(self.panes,BASE,world(p,u,v,.005)),(p,u,v))
                for point in (p.at(.98,.99),p.at(.01,.41),p.at(.46,.32,-.007)):
                    self.assertIsNone(locate(self.panes,point))
        self.assertEqual(walls,{0,1,2,3})

    def test_no_default_for_unknown_or_ambiguous_site(self):
        p=self.panes[33][1]
        self.assertEqual(update({},self.panes,BASE,(530.,475.,3.0),3),{})
        for point in ((0,0),(0,0,float("nan")),(0,float("inf"),0)):
            with self.assertRaises(ValueError):
                locate(self.panes,point)
        with self.assertRaises(ValueError):
            locate({33:[p,p]},p.at(.3,.7))
        with self.assertRaises(ValueError):
            update({},self.panes,BASE,world(p),4)
        with self.assertRaises(ValueError):
            batch(self.model,{"33.9":{"uv":[.3,.7],"stage":1}})

    def test_irregular_loss_is_repeatable_nested_and_conserves_area(self):
        for group in self.panes.values():
            for p in group:
                for uv in ((.5,.5),(.02,.98),(.83,.39)):
                    previous=None
                    for stage in (1,2,3):
                        shape=silhouette("test/a",p,*uv,stage)
                        self.assertEqual(shape,silhouette("test/a",p,*uv,stage))
                        self.assertNotEqual(shape,silhouette("test/b",p,*uv,stage))
                        hole=area([inner for _,inner in shape])
                        self.assertGreater(hole,0.)
                        self.assertAlmostEqual(hole+sum(area(t) for t in pieces(shape)),1.)
                        if previous:
                            self.assertEqual([a for a,_ in shape],[a for a,_ in previous])
                            for (_,q),(_,r) in zip(previous,shape):
                                self.assertGreater(dist(uv,r),dist(uv,q))
                        previous=shape

    def test_restore_neighbours_and_independent_order(self):
        a,b=self.panes[33][:2]
        c=self.panes[34][0]
        def change(row,p,stage,u=.38):
            return update(row,self.panes,BASE,world(p,u),stage)
        prior=change({},b,1)
        later=change(json.loads(json.dumps(prior)),b,3,.66)
        self.assertEqual(prior,{"33.1":{"uv":[.38,.58],"stage":1}})
        self.assertEqual(later,{"33.1":{"uv":[.38,.58],"stage":3}})
        self.assertEqual(later,change(later,b,2,.24))
        both=change(change(later,a,1),c,2)
        self.assertEqual(both,change(change(later,c,2),a,1))
        plain=batch(self.model,{})
        single=batch(self.model,later)
        changed=batch(self.model,both)
        self.assertEqual({k for k in plain if plain[k]!=changed[k]},set(both))
        self.assertEqual(single["33.1"],changed["33.1"])
        self.assertEqual(changed,batch(self.model,json.loads(json.dumps(both))))
        self.assertEqual(plain,batch(self.model,{}))
